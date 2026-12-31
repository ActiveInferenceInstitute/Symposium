"""Calendar export functionality for symposium schedules."""

import logging
import math
import os
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, Dict, List, Optional

import pytz
from icalendar import Calendar, Event

logger = logging.getLogger(__name__)


def _ics_interval(start: datetime, end: datetime) -> tuple[datetime, datetime]:
    """Check the UTC seconds that the iCalendar writer will actually publish."""

    def utc_second(value: datetime) -> datetime:
        # Datetime subclasses can retain nanoseconds when microsecond is set to zero.
        dt = value.astimezone(pytz.UTC)
        return datetime(dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second, tzinfo=pytz.UTC)

    try:
        first = utc_second(start)
        last = utc_second(end)
    except OverflowError as exc:
        raise ValueError("timestamp outside the UTC calendar range") from exc
    if last <= first:
        raise ValueError("expected a time after start_time at whole-second precision")
    return first, last


class ScheduleExporter:
    """Exporter for symposium schedules to calendar formats."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize schedule exporter.

        Args:
            config: Optional configuration dictionary
        """
        self.config = config or {}
        self.timezone = pytz.timezone(self.config.get("timezone", "UTC"))

    def parse_schedule_data(self, schedule_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse schedule data into structured event format.

        Args:
            schedule_data: Raw schedule data

        Returns:
            List of structured event dictionaries
        """
        events = []

        # Handle different input formats
        if isinstance(schedule_data, dict):
            if "events" in schedule_data:
                events = schedule_data["events"]
            elif "sessions" in schedule_data:
                events = schedule_data["sessions"]
            else:
                # Single event
                events = [schedule_data]

        elif isinstance(schedule_data, list):
            events = schedule_data

        # Validate and structure events
        structured_events = []
        for event in events:
            structured_event = self._structure_event(event)
            if structured_event:
                structured_events.append(structured_event)

        logger.info(f"Parsed {len(structured_events)} events from schedule data")
        return structured_events

    def _structure_event(self, event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Structure individual event data.

        Args:
            event: Raw event data

        Returns:
            Structured event dictionary or None for missing required fields.
            Invalid timestamps or durations raise ValueError to prevent partial publication.
        """
        try:
            # Required fields validation
            if not event.get("title"):
                logger.warning(f"Event missing title: {event}")
                return None

            if not event.get("start_time"):
                logger.warning(f"Event missing start_time: {event}")
                return None

            start_dt = self._parse_datetime(event["start_time"])
            end_time = event.get("end_time")
            if end_time is not None and not (isinstance(end_time, str) and not end_time.strip()):
                try:
                    end_dt = self._parse_datetime(end_time)
                    _ics_interval(start_dt, end_dt)
                except ValueError as exc:
                    raise ValueError(f"Invalid end_time for {event['title']}: {exc}") from exc
            else:
                end_dt = self._end_from_duration(start_dt, event)

            # Structure the event
            structured = {
                "uid": event.get("uid", str(uuid.uuid4())),
                "title": event["title"],
                "description": event.get("description", ""),
                "start_time": start_dt,
                "end_time": end_dt,
                "location": event.get("location", ""),
                "organizer": event.get("organizer", ""),
                "speakers": event.get("speakers", []),
                "category": event.get("category", "General"),
                "url": event.get("url", ""),
                "tags": event.get("tags", []),
            }

            return structured

        except ValueError:
            raise
        except Exception as e:
            logger.error(f"Error structuring event {event.get('title', 'Unknown')}: {e}")
            return None

    @staticmethod
    def _end_from_duration(start: datetime, event: Dict[str, Any]) -> datetime:
        """Default a missing duration to one hour and reject an invalid supplied value."""
        value = event.get("duration_hours")
        if (
            value is None
            or (isinstance(value, str) and not value.strip())
            or (isinstance(value, float) and math.isnan(value))
        ):
            value = 1

        try:
            hours = float(value)
            if isinstance(value, bool) or not math.isfinite(hours) or hours <= 0:
                raise ValueError
            end = start + timedelta(hours=hours)
            _ics_interval(start, end)
            return end
        except (ValueError, TypeError, OverflowError) as exc:
            raise ValueError(
                f"Invalid duration_hours for {event['title']}: expected a positive finite duration "
                "that advances the calendar by at least one displayed second"
            ) from exc

    def _parse_datetime(self, time_str: str | datetime) -> datetime:
        """Preserve ISO instants; interpret naive values in the configured timezone."""
        try:
            dt = time_str if isinstance(time_str, datetime) else datetime.fromisoformat(time_str)
            if dt.tzinfo is None:
                return self.timezone.localize(dt)
            return dt.astimezone(self.timezone)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"Invalid event datetime: {time_str!r}") from exc

    def create_ics_calendar(
        self,
        events: List[Dict[str, Any]],
        calendar_name: str = "Symposium Schedule",
        description: str = "Active Inference Symposium Schedule",
    ) -> Calendar:
        """Create ICS calendar from structured events.

        Args:
            events: List of structured event dictionaries
            calendar_name: Name of the calendar
            description: Calendar description

        Returns:
            ICS Calendar object
        """
        cal = Calendar()
        cal.add("prodid", f"-//Symposium Calendar//{calendar_name}//EN")
        cal.add("version", "2.0")
        cal.add("calscale", "GREGORIAN")
        cal.add("method", "PUBLISH")
        cal.add("x-wr-calname", calendar_name)
        if description:
            cal.add("x-wr-caldesc", description)
        cal.add("x-wr-timezone", str(self.timezone))

        # Add events to calendar
        for event_data in events:
            event = self._create_ics_event(event_data)
            cal.add_component(event)

        logger.info(f"Created ICS calendar '{calendar_name}' with {len(events)} events")
        return cal

    def _create_ics_event(self, event_data: Dict[str, Any]) -> Event:
        """Create ICS event from structured event data.

        Args:
            event_data: Structured event dictionary

        Returns:
            ICS Event object
        """
        event = Event()

        # Basic event properties
        event.add("uid", event_data["uid"])
        event.add("summary", event_data["title"])
        # A local time with TZID cannot distinguish the two instants in
        # a repeated clock hour. UTC preserves the offset chosen by the author.
        start, end = _ics_interval(event_data["start_time"], event_data["end_time"])
        event.add("dtstart", start)
        event.add("dtend", end)
        now = datetime.now(pytz.UTC)
        event.add("dtstamp", now)
        event.add("created", now)
        event.add("last-modified", now)

        # Optional properties
        if event_data["description"]:
            event.add("description", event_data["description"])

        if event_data["location"]:
            event.add("location", event_data["location"])

        if event_data["organizer"]:
            event.add("organizer", event_data["organizer"])

        if event_data["url"]:
            event.add("url", event_data["url"])

        # Categories
        if event_data["category"]:
            event.add("categories", event_data["category"])

        # Custom properties for symposium
        if event_data["speakers"]:
            speakers_str = ", ".join(event_data["speakers"])
            event.add("x-symposium-speakers", speakers_str)

        if event_data["tags"]:
            tags_str = ", ".join(event_data["tags"])
            event.add("x-symposium-tags", tags_str)

        return event

    def export_ics_file(
        self,
        events: List[Dict[str, Any]],
        output_path: Path,
        calendar_name: str = "Symposium Schedule",
        description: str = "Active Inference Symposium Schedule",
    ) -> bool:
        """Export events to ICS file.

        Args:
            events: List of structured event dictionaries
            output_path: Output file path
            calendar_name: Name of the calendar
            description: Calendar description

        Returns:
            Success status
        """
        temporary_path: Path | None = None
        try:
            # Create calendar
            cal = self.create_ics_calendar(events, calendar_name, description)

            # Convert to ICS format (this is where errors might occur)
            ics_content = cal.to_ical()

            output_path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(
                mode="wb",
                dir=output_path.parent,
                prefix=f".{output_path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)
                if temporary.write(ics_content) != len(ics_content):
                    raise OSError("Incomplete calendar write")
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temporary_path, output_path)
            temporary_path = None

            logger.info(f"ICS calendar exported to {output_path}")
            return True

        except Exception as e:
            logger.error(f"Error exporting ICS file: {e}")
            return False
        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError as exc:
                    logger.warning(
                        "Could not remove calendar temporary file %s: %s", temporary_path, exc
                    )

    def export_symposium_schedule(
        self,
        schedule_data: Dict[str, Any],
        output_path: Path,
        calendar_name: str = "Active Inference Symposium",
        description: str = "Active Inference Symposium Schedule",
    ) -> bool:
        """Export complete symposium schedule to ICS format.

        Args:
            schedule_data: Symposium schedule data
            output_path: Output file path
            calendar_name: Calendar name
            description: Calendar description

        Returns:
            Success status
        """
        try:
            # Parse schedule data
            events = self.parse_schedule_data(schedule_data)

            if not events:
                logger.error("No valid events found in schedule data")
                return False

            # Export to ICS
            success = self.export_ics_file(events, output_path, calendar_name, description)

            if success:
                logger.info(f"Successfully exported symposium schedule with {len(events)} events")

            return success

        except Exception as e:
            logger.error(f"Error exporting symposium schedule: {e}")
            return False

    def export_from_csv(
        self, csv_path: Path, output_path: Path, calendar_name: str = "Symposium Schedule", **kwargs
    ) -> bool:
        """Export schedule from CSV file to ICS format.

        Args:
            csv_path: Path to CSV file with schedule data
            output_path: Output ICS file path
            calendar_name: Calendar name
            **kwargs: Additional configuration

        Returns:
            Success status
        """
        try:
            # Load CSV data
            import pandas as pd

            # Preserve blank optional fields. Values such as #N/A or NULL must
            # reach timestamp validation instead of silently becoming blank.
            df = pd.read_csv(csv_path, keep_default_na=False)

            # Convert to schedule format and structure events
            events = []
            for _, row in df.iterrows():
                duration = row.get("duration_hours")
                end_time = row.get("end_time")
                event = {
                    "title": row.get("title", row.get("session", "Untitled")),
                    "start_time": row.get("start_time", row.get("datetime", "")),
                    "end_time": None if pd.isna(end_time) else str(end_time).strip(),
                    "description": row.get("description", row.get("abstract", "")),
                    "location": row.get("location", row.get("venue", "")),
                    "speakers": [
                        s.strip() for s in str(row.get("speakers", "")).split(",") if s.strip()
                    ],
                    "category": row.get("category", row.get("type", "General")),
                    "duration_hours": None if pd.isna(duration) else duration,
                }
                events.append(event)

            # Validate the entire input before replacing a published calendar.
            structured_events = []
            for event in events:
                structured = self._structure_event(event)
                if structured is None:
                    raise ValueError("CSV event is missing a required title or start_time")
                structured_events.append(structured)

            if not structured_events:
                logger.error("No valid events found in CSV data")
                return False

            # Export to ICS
            return self.export_ics_file(structured_events, output_path, calendar_name, **kwargs)

        except Exception as e:
            logger.error(f"Error exporting from CSV: {e}")
            return False

    def validate_schedule(self, events: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Validate schedule data and detect issues.

        Args:
            events: List of structured event dictionaries

        Returns:
            Validation report dictionary
        """
        report: Dict[str, Any] = {
            "total_events": len(events),
            "valid_events": 0,
            "warnings": [],
            "errors": [],
            "conflicts": [],
        }

        event_times: list[tuple[datetime, datetime]] = []

        for event in events:
            # Check required fields
            if not event.get("title"):
                report["errors"].append(f"Event missing title: {event}")
                continue

            if not event.get("start_time"):
                report["errors"].append(f"Event missing start_time: {event['title']}")
                continue

            # Structure event to get datetime objects
            try:
                structured_event = self._structure_event(event)
            except ValueError as exc:
                report["errors"].append(f"Invalid event time for {event['title']}: {exc}")
                continue
            if not structured_event:
                report["errors"].append(f"Event could not be structured: {event['title']}")
                continue

            # Check for conflicts
            event_start = structured_event["start_time"]
            event_end = structured_event["end_time"]

            for existing_start, existing_end in event_times:
                if event_start < existing_end and event_end > existing_start:
                    report["conflicts"].append(
                        {
                            "event1": f"{existing_start} - {existing_end}",
                            "event2": f"{event['title']} ({event_start} - {event_end})",
                        }
                    )
                    break

            event_times.append((event_start, event_end))
            report["valid_events"] += 1

        logger.info(
            f"Schedule validation: {report['valid_events']}/{report['total_events']} valid events"
        )
        return report
