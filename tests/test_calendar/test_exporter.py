"""Tests for calendar export functionality."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import icalendar
import pandas as pd
import pytest

import symposium.calendar.exporter as exporter_module
from symposium.calendar.exporter import ScheduleExporter


class TestScheduleExporter:
    """Tests for ScheduleExporter class."""

    @pytest.fixture
    def sample_event_data(self):
        """Sample event data for testing."""
        return {
            "title": "Keynote: Active Inference Overview",
            "start_time": "2025-06-15 09:00:00",
            "description": "Opening keynote on active inference principles",
            "location": "Main Auditorium",
            "organizer": "Dr. Karl Friston",
            "speakers": ["Karl Friston"],
            "category": "Keynote",
            "url": "https://symposium.ai/session/1",
            "tags": ["keynote", "active-inference"],
        }

    @pytest.fixture
    def sample_schedule_data(self):
        """Sample schedule data for testing."""
        return {
            "events": [
                {
                    "title": "Registration",
                    "start_time": "2025-06-15 08:00:00",
                    "description": "Registration and welcome coffee",
                    "location": "Registration Desk",
                    "category": "Registration",
                },
                {
                    "title": "Keynote: Active Inference Overview",
                    "start_time": "2025-06-15 09:00:00",
                    "description": "Opening keynote on active inference principles",
                    "location": "Main Auditorium",
                    "speakers": ["Karl Friston"],
                    "category": "Keynote",
                },
                {
                    "title": "Coffee Break",
                    "start_time": "2025-06-15 10:30:00",
                    "description": "Morning coffee break",
                    "location": "Exhibition Hall",
                    "category": "Break",
                },
            ]
        }

    @pytest.fixture
    def exporter(self):
        """ScheduleExporter instance for testing."""
        return ScheduleExporter({"timezone": "UTC"})

    def test_init_default_config(self):
        """Test initialization with default configuration."""
        exporter = ScheduleExporter()
        assert exporter.config == {}
        assert exporter.timezone.zone == "UTC"

    def test_init_custom_config(self):
        """Test initialization with custom configuration."""
        config = {"timezone": "America/New_York"}
        exporter = ScheduleExporter(config)
        assert exporter.config == config
        assert "America/New_York" in str(exporter.timezone)

    def test_structure_event_valid(self, sample_event_data):
        """Test structuring valid event data."""
        exporter = ScheduleExporter()
        result = exporter._structure_event(sample_event_data)

        assert result is not None
        assert result["title"] == sample_event_data["title"]
        assert result["description"] == sample_event_data["description"]
        assert result["location"] == sample_event_data["location"]
        assert result["category"] == sample_event_data["category"]
        assert "uid" in result
        assert "start_time" in result
        assert "end_time" in result

    def test_structure_event_missing_title(self):
        """Test structuring event with missing title."""
        exporter = ScheduleExporter()
        event_data = {"start_time": "2025-06-15 09:00:00"}

        result = exporter._structure_event(event_data)
        assert result is None

    def test_structure_event_missing_start_time(self):
        """Test structuring event with missing start_time."""
        exporter = ScheduleExporter()
        event_data = {"title": "Test Event"}

        result = exporter._structure_event(event_data)
        assert result is None

    def test_parse_datetime_various_formats(self):
        """Test parsing datetime in various formats."""
        exporter = ScheduleExporter()

        # Test different formats
        formats = [
            "2025-06-15 09:00:00",
            "2025-06-15T09:00:00",
            "2025-06-15 09:00",
            "2025-06-15T09:00",
        ]

        for time_str in formats:
            result = exporter._parse_datetime(time_str)
            assert result is not None
            assert result.year == 2025
            assert result.month == 6
            assert result.day == 15

    @pytest.mark.parametrize(
        "value", ["invalid_datetime", "2025-02-30T09:00:00", "2025-06-15T09:00:00+25:00", ""]
    )
    def test_parse_datetime_invalid(self, value):
        exporter = ScheduleExporter()
        with pytest.raises(ValueError):
            exporter._parse_datetime(value)

    def test_parse_schedule_data_dict_format(self, sample_schedule_data):
        """Test parsing schedule data in dictionary format."""
        exporter = ScheduleExporter()
        events = exporter.parse_schedule_data(sample_schedule_data)

        assert len(events) == 3
        assert events[0]["title"] == "Registration"
        assert events[1]["title"] == "Keynote: Active Inference Overview"

    def test_parse_schedule_data_list_format(self):
        """Test parsing schedule data in list format."""
        schedule_data = [
            {"title": "Event 1", "start_time": "2025-06-15 09:00:00"},
            {"title": "Event 2", "start_time": "2025-06-15 10:00:00"},
        ]

        exporter = ScheduleExporter()
        events = exporter.parse_schedule_data(schedule_data)

        assert len(events) == 2
        assert events[0]["title"] == "Event 1"
        assert events[1]["title"] == "Event 2"

    def test_parse_schedule_data_single_event(self):
        """Test parsing single event data."""
        schedule_data = {"title": "Single Event", "start_time": "2025-06-15 09:00:00"}

        exporter = ScheduleExporter()
        events = exporter.parse_schedule_data(schedule_data)

        assert len(events) == 1
        assert events[0]["title"] == "Single Event"

    def test_create_ics_calendar(self, sample_schedule_data, exporter):
        """Test creating ICS calendar from events."""
        events = exporter.parse_schedule_data(sample_schedule_data)
        calendar_name = "Test Symposium"
        description = "Test calendar description"

        cal = exporter.create_ics_calendar(events, calendar_name, description)

        assert isinstance(cal, icalendar.Calendar)
        assert cal["prodid"] == f"-//Symposium Calendar//{calendar_name}//EN"
        assert cal["x-wr-calname"] == calendar_name
        assert cal["x-wr-caldesc"] == description

        # Check that events were added
        components = cal.subcomponents
        assert len([c for c in components if isinstance(c, icalendar.Event)]) == 3

    def test_create_ics_event(self, sample_event_data, exporter):
        """Test creating individual ICS event."""
        structured_event = exporter._structure_event(sample_event_data)
        event = exporter._create_ics_event(structured_event)

        assert isinstance(event, icalendar.Event)
        assert event["summary"] == sample_event_data["title"]
        assert event["description"] == sample_event_data["description"]
        assert event["location"] == sample_event_data["location"]
        assert event["uid"] == structured_event["uid"]

    def test_export_ics_file(self, sample_schedule_data, exporter, tmp_path):
        """Test exporting events to ICS file."""
        events = exporter.parse_schedule_data(sample_schedule_data)
        output_path = tmp_path / "test_schedule.ics"

        success = exporter.export_ics_file(events, output_path, "Test Calendar")

        assert success
        assert output_path.exists()

        # Verify file content
        with open(output_path, "rb") as f:
            content = f.read()

        cal = icalendar.Calendar.from_ical(content)
        assert cal["x-wr-calname"] == "Test Calendar"

    def test_export_symposium_schedule(self, sample_schedule_data, exporter, tmp_path):
        """Test exporting complete symposium schedule."""
        output_path = tmp_path / "symposium_schedule.ics"

        success = exporter.export_symposium_schedule(
            sample_schedule_data, output_path, "Active Inference Symposium 2025"
        )

        assert success
        assert output_path.exists()

        # Verify calendar content
        with open(output_path, "rb") as f:
            content = f.read()

        cal = icalendar.Calendar.from_ical(content)
        assert cal["x-wr-calname"] == "Active Inference Symposium 2025"

    def test_export_from_csv(self, exporter, tmp_path):
        """Test exporting schedule from CSV file."""
        # Create test CSV file
        csv_path = tmp_path / "schedule.csv"
        csv_content = """title,start_time,description,location,category
Event 1,2025-06-15 09:00:00,First event,Room A,Session
Event 2,2025-06-15 10:00:00,Second event,Room B,Session
"""

        with open(csv_path, "w") as f:
            f.write(csv_content)

        output_path = tmp_path / "from_csv.ics"
        success = exporter.export_from_csv(csv_path, output_path, "CSV Calendar")

        assert success
        assert output_path.exists()

    def test_mixed_csv_durations_and_calendar_description(self, exporter, tmp_path):
        csv = tmp_path / "schedule.csv"
        csv.write_text(
            "title,start_time,duration_hours,description\n"
            "Opening,2026-01-01T09:00:00Z,,Event details\n"
            "Workshop,2026-01-01T10:00:00Z,1.5,Workshop details\n"
            "Closing,2026-01-01T12:00:00Z,  ,Closing details\n",
            encoding="utf-8",
        )
        output = tmp_path / "schedule.ics"
        description = "Full schedule, including workshops"
        assert exporter.export_from_csv(csv, output, description=description)
        calendar = icalendar.Calendar.from_ical(output.read_bytes())
        events = calendar.walk("VEVENT")
        assert str(calendar["X-WR-CALDESC"]) == description
        assert str(events[0]["DESCRIPTION"]) == "Event details"
        assert [event.decoded("DTEND") - event.decoded("DTSTART") for event in events] == [
            timedelta(hours=1),
            timedelta(minutes=90),
            timedelta(hours=1),
        ]

    @pytest.mark.parametrize("start_column", ["start_time", "datetime"])
    def test_missing_csv_start_rejects_entire_calendar(self, exporter, tmp_path, start_column):
        csv = tmp_path / "schedule.csv"
        csv.write_text(
            f"title,{start_column},duration_hours\nOpening,2026-01-01T09:00:00Z,1\nWorkshop,,1.5\n",
            encoding="utf-8",
        )
        output = tmp_path / "schedule.ics"
        output.write_bytes(b"previous calendar\r\n")
        assert not exporter.export_from_csv(csv, output)
        assert output.read_bytes() == b"previous calendar\r\n"
        assert set(tmp_path.iterdir()) == {csv, output}

    def test_bad_csv_duration_preserves_existing_file(self, exporter, tmp_path, caplog):
        csv = tmp_path / "schedule.csv"
        csv.write_text(
            "title,start_time,duration_hours\n"
            "Opening,2026-01-01T09:00:00Z,\n"
            "Workshop,2026-01-01T10:00:00Z,invalid\n",
            encoding="utf-8",
        )
        output = tmp_path / "schedule.ics"
        output.write_bytes(b"existing")
        assert not exporter.export_from_csv(csv, output)
        assert "Invalid duration_hours for Workshop" in caplog.text
        assert output.read_bytes() == b"existing"

    def test_csv_repeated_hour_preserves_both_instants(self, tmp_path):
        exporter = ScheduleExporter({"timezone": "America/New_York"})
        csv = tmp_path / "schedule.csv"
        csv.write_text(
            "title,start_time,end_time,duration_hours\n"
            "Workshop,2026-11-01T01:30:00-04:00,2026-11-01T01:30:00-05:00,\n",
            encoding="utf-8",
        )
        output = tmp_path / "schedule.ics"
        assert exporter.export_from_csv(csv, output)
        calendar = icalendar.Calendar.from_ical(output.read_bytes())
        (event,) = calendar.walk("VEVENT")
        assert event.decoded("DTSTART") == datetime(2026, 11, 1, 5, 30, tzinfo=timezone.utc)
        assert event.decoded("DTEND") == datetime(2026, 11, 1, 6, 30, tzinfo=timezone.utc)

    def test_csv_explicit_end_precedes_duration(self, exporter, tmp_path):
        csv = tmp_path / "schedule.csv"
        csv.write_text(
            "title,start_time,end_time,duration_hours\n"
            "Opening,2026-01-01T09:00:00Z,2026-01-01T09:15:00Z,\n"
            "Talk,2026-01-01T09:15:00Z, 2026-01-01T10:45:00+01:00 ,invalid\n"
            "Workshop,2026-01-01T10:00:00Z,,1.5\n"
            "Closing,2026-01-01T12:00:00Z,   ,\n",
            encoding="utf-8",
        )
        output = tmp_path / "schedule.ics"
        assert exporter.export_from_csv(csv, output)
        calendar = icalendar.Calendar.from_ical(output.read_bytes())
        assert [event.decoded("DTEND") for event in calendar.walk("VEVENT")] == [
            datetime(2026, 1, 1, 9, 15, tzinfo=timezone.utc),
            datetime(2026, 1, 1, 9, 45, tzinfo=timezone.utc),
            datetime(2026, 1, 1, 11, 30, tzinfo=timezone.utc),
            datetime(2026, 1, 1, 13, 0, tzinfo=timezone.utc),
        ]

    @pytest.mark.parametrize(
        "end_time",
        [
            "not-a-timestamp",
            "#N/A",
            "NULL",
            "None",
            "2026-01-01T10:00:00Z",
            "2026-01-01T10:30:00+01:00",
            "9999-12-31T23:59:59-01:00",
        ],
    )
    def test_bad_csv_end_preserves_existing_file(self, exporter, tmp_path, caplog, end_time):
        csv = tmp_path / "schedule.csv"
        csv.write_text(
            "title,start_time,end_time,duration_hours\n"
            "Opening,2026-01-01T09:00:00Z,,\n"
            f"Workshop,2026-01-01T10:00:00Z,{end_time},1.5\n",
            encoding="utf-8",
        )
        output = tmp_path / "schedule.ics"
        output.write_bytes(b"previous calendar\r\n")
        assert not exporter.export_from_csv(csv, output)
        assert "Invalid end_time for Workshop" in caplog.text
        assert output.read_bytes() == b"previous calendar\r\n"
        assert set(tmp_path.iterdir()) == {csv, output}

    @pytest.mark.parametrize("end", [False, 0, [], {}])
    def test_invalid_explicit_end_preserves_calendar(self, exporter, tmp_path, end):
        valid = {"title": "Opening", "start_time": "2026-01-01T09:00:00Z"}
        bad = {**valid, "title": "Workshop", "end_time": end, "duration_hours": 1.5}
        report = exporter.validate_schedule([valid, bad])
        assert report["valid_events"] == 1
        assert len(report["errors"]) == 1
        assert "Invalid end_time for Workshop" in report["errors"][0]
        output = tmp_path / "schedule.ics"
        output.write_bytes(b"existing")
        assert not exporter.export_symposium_schedule([valid, bad], output)
        assert output.read_bytes() == b"existing"
        assert set(tmp_path.iterdir()) == {output}

    @pytest.mark.parametrize(
        "timing",
        [{"end_time": "2026-01-01T10:00:00.900+01:00"}, {"duration_hours": 0.5 / 3600}],
    )
    def test_same_calendar_second_preserves_existing_file(self, exporter, tmp_path, timing):
        event = {"title": "Demo", "start_time": "2026-01-01T09:00:00.100Z", **timing}
        report = exporter.validate_schedule([event])
        assert report["valid_events"] == 0
        assert f"Invalid {next(iter(timing))} for Demo" in report["errors"][0]
        output = tmp_path / "schedule.ics"
        output.write_bytes(b"existing")
        assert not exporter.export_symposium_schedule([event], output)
        assert output.read_bytes() == b"existing"
        assert set(tmp_path.iterdir()) == {output}

    @pytest.mark.parametrize(
        "timing",
        [{"end_time": "2026-01-01T10:00:01.100+01:00"}, {"duration_hours": 0.2 / 3600}],
    )
    def test_subsecond_interval_crossing_second_round_trips(self, exporter, tmp_path, timing):
        event = {"title": "Demo", "start_time": "2026-01-01T09:00:00.900Z", **timing}
        output = tmp_path / "schedule.ics"
        assert exporter.export_symposium_schedule([event], output)
        (entry,) = icalendar.Calendar.from_ical(output.read_bytes()).walk("VEVENT")
        assert entry.decoded("DTSTART") == datetime(2026, 1, 1, 9, tzinfo=timezone.utc)
        assert entry.decoded("DTEND") - entry.decoded("DTSTART") == timedelta(seconds=1)

    @pytest.mark.parametrize(
        "end",
        ["09:00:00.100000002", "09:00:00.900000002", "09:00:00.999999999"],
    )
    def test_timestamp_nanoseconds_cannot_order_identical_seconds(self, exporter, end):
        event = {
            "title": "Demo",
            "start_time": pd.Timestamp("2026-01-01T09:00:00.900000001Z"),
            "end_time": pd.Timestamp(f"2026-01-01T{end}Z"),
        }
        with pytest.raises(ValueError, match="Invalid end_time for Demo"):
            exporter.parse_schedule_data(event)

    def test_timestamp_subclass_publishes_whole_utc_seconds(self, exporter):
        event = {
            "title": "Demo",
            "start_time": pd.Timestamp("2026-01-01T09:00:00.999999999Z"),
            "end_time": pd.Timestamp("2026-01-01T10:00:01.000000001+01:00"),
        }
        calendar = exporter.create_ics_calendar(exporter.parse_schedule_data(event))
        (entry,) = icalendar.Calendar.from_ical(calendar.to_ical()).walk("VEVENT")
        assert entry.decoded("DTSTART") == datetime(2026, 1, 1, 9, tzinfo=timezone.utc)
        assert entry.decoded("DTEND") == datetime(2026, 1, 1, 9, 0, 1, tzinfo=timezone.utc)

    def test_structured_event_cannot_publish_an_empty_interval(self, exporter):
        event = exporter.parse_schedule_data(
            {"title": "Demo", "start_time": "2026-01-01T09:00:00.100Z"}
        )[0]
        event["end_time"] = event["start_time"] + timedelta(milliseconds=100)
        with pytest.raises(ValueError, match="whole-second precision"):
            exporter.create_ics_calendar([event])

    @pytest.mark.parametrize("end", [None, "", "   "])
    def test_blank_end_uses_duration(self, exporter, end):
        event = {
            "title": "Workshop",
            "start_time": "2026-01-01T09:00:00Z",
            "end_time": end,
            "duration_hours": 1.5,
        }
        structured = exporter.parse_schedule_data(event)[0]
        assert structured["end_time"] - structured["start_time"] == timedelta(minutes=90)

    @pytest.mark.parametrize("duration", [None, "", "  ", float("nan")])
    def test_missing_duration_defaults_to_one_hour(self, exporter, duration):
        event = {
            "title": "Opening",
            "start_time": "2026-01-01T09:00:00Z",
            "duration_hours": duration,
        }
        structured = exporter.parse_schedule_data(event)[0]
        assert structured["end_time"] - structured["start_time"] == timedelta(hours=1)
        assert exporter.validate_schedule([event])["valid_events"] == 1

    @pytest.mark.parametrize("duration", [0, -1, "bad", float("inf"), True, "1e200"])
    def test_invalid_duration_rejects_publication(self, exporter, tmp_path, duration):
        valid = {"title": "Opening", "start_time": "2026-01-01T09:00:00Z"}
        bad = {**valid, "title": "Workshop", "duration_hours": duration}
        report = exporter.validate_schedule([valid, bad])
        assert report["valid_events"] == 1
        assert len(report["errors"]) == 1
        assert "duration_hours" in report["errors"][0] and "Workshop" in report["errors"][0]
        output = tmp_path / "schedule.ics"
        output.write_bytes(b"existing")
        assert not exporter.export_symposium_schedule([valid, bad], output)
        assert output.read_bytes() == b"existing"

    def test_explicit_end_time_and_empty_calendar_description(self, exporter):
        event = {
            "title": "Opening",
            "start_time": "2026-01-01T09:00:00Z",
            "end_time": "2026-01-01T09:15:00Z",
            "duration_hours": 0,
        }
        events = exporter.parse_schedule_data(event)
        assert events[0]["end_time"] - events[0]["start_time"] == timedelta(minutes=15)
        assert "X-WR-CALDESC" not in exporter.create_ics_calendar(events, description="")

    def test_validate_schedule_valid(self, sample_schedule_data, exporter):
        """Test validating valid schedule."""
        events = exporter.parse_schedule_data(sample_schedule_data)
        report = exporter.validate_schedule(events)

        assert report["total_events"] == 3
        assert report["valid_events"] == 3
        assert len(report["errors"]) == 0
        assert len(report["conflicts"]) == 0

    def test_validate_schedule_with_conflicts(self, exporter):
        """Test validating schedule with time conflicts."""
        conflicting_events = [
            {
                "title": "Event 1",
                "start_time": "2025-06-15 09:00:00",
                "end_time": "2025-06-15 10:00:00",
            },
            {
                "title": "Event 2",
                "start_time": "2025-06-15 09:30:00",  # Overlaps with Event 1
                "end_time": "2025-06-15 10:30:00",
            },
        ]

        report = exporter.validate_schedule(conflicting_events)

        assert report["total_events"] == 2
        assert report["valid_events"] == 2
        assert len(report["conflicts"]) == 1

    def test_validate_schedule_invalid_events(self, exporter):
        """Test validating schedule with invalid events."""
        invalid_events = [
            {"title": "Valid Event", "start_time": "2025-06-15 09:00:00"},
            {"title": "", "start_time": "2025-06-15 10:00:00"},  # Missing title
            {"title": "No Start Time"},  # Missing start_time
        ]

        report = exporter.validate_schedule(invalid_events)

        assert report["total_events"] == 3
        assert report["valid_events"] == 1  # Only first event is valid
        assert len(report["errors"]) == 2

    def test_export_ics_file_with_error(self, exporter, tmp_path):
        """Test handling errors during ICS export."""
        # Test with invalid event data that will cause to_ical to fail
        events = [{"title": "Test Event", "start_time": "invalid_date"}]
        output_path = tmp_path / "test.ics"

        success = exporter.export_ics_file(events, output_path)

        assert not success
        assert not output_path.exists()

    def test_parse_schedule_data_empty(self, exporter):
        """Test parsing empty schedule data."""
        events = exporter.parse_schedule_data({})

        assert len(events) == 0

    def test_parse_schedule_data_invalid_format(self, exporter):
        """Test parsing schedule data in invalid format."""
        events = exporter.parse_schedule_data("invalid format")

        assert len(events) == 0

    @pytest.mark.parametrize(
        "value,utc_hour",
        [
            ("2025-06-15T13:00:00Z", 13),
            ("2025-06-15T09:00:00-04:00", 13),
            ("2025-06-15T15:00:00+02:00", 13),
            ("2025-06-15 09:00:00", 13),
            ("2025-06-15T09:00:00", 13),
            ("2025-06-15 09:00", 13),
            ("2025-06-15T09:00", 13),
            ("2025-06-15", 4),
            (datetime(2025, 6, 15, 9), 13),
            (datetime(2025, 6, 15, 13, tzinfo=timezone.utc), 13),
        ],
    )
    def test_export_round_trips_instants_and_naive_timezone(self, tmp_path, value, utc_hour):
        exporter = ScheduleExporter({"timezone": "America/New_York"})
        output = tmp_path / "schedule.ics"
        output.write_bytes(b"previous calendar\r\n")
        assert exporter.export_symposium_schedule(
            [{"title": "Synthetic event", "start_time": value}], output
        )
        calendar = icalendar.Calendar.from_ical(output.read_bytes())
        events = [component for component in calendar.walk() if component.name == "VEVENT"]
        assert len(events) == 1
        expected = datetime(2025, 6, 15, utc_hour, tzinfo=timezone.utc)
        assert events[0].decoded("dtstart").astimezone(timezone.utc) == expected
        assert events[0].decoded("dtend").astimezone(timezone.utc) == expected + timedelta(hours=1)
        assert str(events[0]["summary"]) == "Synthetic event"
        assert set(tmp_path.iterdir()) == {output}

    @pytest.mark.parametrize("field", ["start_time", "end_time"])
    def test_invalid_timestamp_rejects_whole_publication(self, exporter, tmp_path, field):
        output = tmp_path / "schedule.ics"
        original = b"previous calendar\r\n"
        output.write_bytes(original)
        invalid = {
            "title": "Invalid event",
            "start_time": "2025-06-15T09:00:00Z",
            "end_time": "2025-06-15T10:00:00Z",
            field: "not-a-timestamp",
        }
        schedule = [
            {"title": "Valid event", "start_time": "2025-06-15T08:00:00Z"},
            invalid,
        ]
        assert not exporter.export_symposium_schedule(schedule, output)
        assert output.read_bytes() == original
        assert set(tmp_path.iterdir()) == {output}
        report = exporter.validate_schedule(schedule)
        assert report["valid_events"] == 1
        assert len(report["errors"]) == 1

    @pytest.mark.parametrize(
        "failure",
        [
            "construction",
            "serialization",
            "creation",
            "write",
            "short_write",
            "flush",
            "close",
            "sync",
            "replace",
        ],
    )
    def test_failed_publication_preserves_existing_bytes_and_other_temps(
        self, exporter, sample_schedule_data, tmp_path, monkeypatch, failure
    ):
        output = tmp_path / "schedule.ics"
        original = b"previous calendar\r\n\x00"
        output.write_bytes(original)
        unrelated = tmp_path / ".schedule.ics.someone-else.tmp"
        unrelated.write_bytes(b"not owned by this export")
        events = exporter.parse_schedule_data(sample_schedule_data)
        owned_temps = []

        def fail(*args, **kwargs):
            raise OSError("Synthetic publication failure")

        if failure == "construction":
            monkeypatch.setattr(exporter, "create_ics_calendar", fail)
        elif failure == "serialization":
            monkeypatch.setattr(icalendar.Calendar, "to_ical", fail)
        elif failure == "creation":
            monkeypatch.setattr(exporter_module, "NamedTemporaryFile", fail)
        elif failure in ("write", "short_write", "flush", "close"):
            create_temporary = exporter_module.NamedTemporaryFile

            class BrokenTemporary:
                def __init__(self, **kwargs):
                    self.file = create_temporary(**kwargs)
                    self.name = self.file.name
                    owned_temps.append(Path(self.name))

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    result = self.file.__exit__(*args)
                    if failure == "close":
                        raise OSError("Synthetic close failure")
                    return result

                def write(self, content):
                    if failure in ("write", "short_write"):
                        self.file.write(content[:7])
                        if failure == "short_write":
                            return 7
                        raise OSError("Synthetic partial write")
                    return self.file.write(content)

                def flush(self):
                    if failure == "flush":
                        raise OSError("Synthetic flush failure")
                    return self.file.flush()

                def fileno(self):
                    return self.file.fileno()

            monkeypatch.setattr(exporter_module, "NamedTemporaryFile", BrokenTemporary)
        elif failure == "sync":
            monkeypatch.setattr(exporter_module.os, "fsync", fail)
        else:
            monkeypatch.setattr(exporter_module.os, "replace", fail)

        assert not exporter.export_ics_file(events, output)
        assert output.read_bytes() == original
        assert unrelated.read_bytes() == b"not owned by this export"
        assert all(not path.exists() for path in owned_temps)
        assert set(tmp_path.iterdir()) == {output, unrelated}
