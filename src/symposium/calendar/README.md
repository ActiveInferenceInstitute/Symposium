# Calendar Module

Calendar and schedule export functionality for the Symposium package.

## Overview

This module provides comprehensive calendar export capabilities for symposium schedules, including ICS (iCalendar) format support for integration with calendar applications.

## Components

### ScheduleExporter
Calendar export utilities for symposium schedules:
- ICS format calendar generation
- Event scheduling and organization
- Multi-format calendar export
- Timezone and recurrence support

## Usage

```python
from symposium.calendar import ScheduleExporter

# Create schedule exporter
exporter = ScheduleExporter(config)

# Export symposium schedule to ICS
exporter.export_symposium_schedule(
    schedule_data, output_path, calendar_name="Active Inference Symposium 2025"
)
```

### Timestamp and publication guarantees

`ScheduleExporter` accepts ISO datetime strings and `datetime` objects. `Z` and
explicit offsets preserve their instant; naive values use the configured timezone.
Invalid supplied timestamps raise `ValueError` instead of becoming the current time.

For both CSV rows and schedule records, an explicit `end_time` takes precedence
over `duration_hours`. It must describe an instant after `start_time`. If the
end is omitted, None or a blank string, the exporter uses the duration.
An explicit zero or false value is invalid and stops the export.
Durations must be positive and finite. The calendar stores UTC times in
whole seconds. Both explicit and calculated ends must still follow the start
after dropping fractional seconds. For example, 09:00:00.9 to 09:00:01.1
is valid. An interval from 09:00:00.1 to 09:00:00.9 would produce a
zero-length event and is rejected. An omitted duration,
a blank cell, whitespace, `None` or a missing numeric value defaults to one
hour. An invalid end or an invalid duration used to calculate the end produces
an event-specific error and stops the export before it can replace the calendar.

A nonempty calendar `description` is serialized as `X-WR-CALDESC` on
`VCALENDAR`. Each event retains its own `DESCRIPTION`.

Calendar serialization completes before publication. The exporter writes, flushes,
syncs and closes its own same-directory temporary file before atomic replacement.
A failed publication preserves an existing destination and cleans only that
operation's temporary file.

This legacy exporter is separate from approved-public calendar generation. These
guarantees do not regenerate or requalify released calendars or books.

## Export Formats

### ICS (iCalendar)
- Standard calendar format compatible with most calendar applications
- Event details including title, description, location, time
- Recurring events and exceptions
- Attendee and organizer information

## Data Requirements

### Schedule Data
- Event titles and descriptions
- Start and end times
- Location information
- Speaker/presenter details
- Session types and categories

### Configuration
- Timezone settings
- Calendar metadata
- Export preferences
- File naming conventions

## Integration

This module integrates with:
- `symposium.core` - Configuration and logging
- `symposium.io` - File writing operations
- External calendar applications - ICS format compatibility

## Features

- **Multi-timezone Support**: Handle events across different timezones
- **Recurring Events**: Support for repeated sessions and workshops
- **Rich Event Data**: Include abstracts, speaker bios, and session materials
- **Validation**: Ensure calendar data integrity and format compliance
- **Error Handling**: Graceful handling of missing or invalid data









