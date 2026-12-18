# Requirements

This directory records product requirements at stable paths throughout their
lifecycle. The next available requirement number is `007`.

| Req ID | Requirement | Description | Status | Agent Prompt | Architecture Decisions |
| --- | --- | --- | --- | --- | --- |
| 001 | [Persistent attendance store](features/001-persistentAttendanceStore.md) | Durable SQLite attendance, observations, scans, migration and queries. | InProgress | [Prompt](prompt/001-persistentAttendanceStore.md) | Pending |
| 002 | [Cancelled sessions](features/002-cancelledSessions.md) | Recognise a configured participant's 😢 reaction as cancellation. | InProgress | [Prompt](prompt/002-cancelledSessions.md) | Pending |
| 003 | [Qt interface assessment](features/003-qtInterfaceAssessment.md) | Assess a Qt interface for the application. | ToDo | [Prompt](prompt/003-qtInterfaceAssessment.md) | Pending |
| 004 | [Current group members](features/004-currentGroupMembers.md) | Collect current group members and available phone numbers without polls. | Completed | [Prompt](prompt/004-currentGroupMembers.md) | [ADR-001](../adr/001-currentGroupMembers.md) |
| 005 | [Combined membership comparison](features/005-combinedMembershipComparison.md) | Combine WhatsApp groups and compare with the website register. | InProgress | [Prompt](prompt/005-combinedMembershipComparison.md) | Not required |
| 006 | [Person identity](features/006-personIdentity.md) | Use website member details, via phone contacts, for real-name attendance. | ToDo | [Prompt](prompt/006-personIdentity.md) | Not required |
