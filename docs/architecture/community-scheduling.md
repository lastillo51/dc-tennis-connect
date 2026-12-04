# DC Tennis Connect — Community Scheduling Architecture

## 1. Purpose

Provide a voluntary community scheduling system that helps
tennis players coordinate court usage and reduce waiting.

Community bookings do not constitute official DPR
reservations, permits, or exclusive rights to public courts.

## 2. Scope

The initial implementation supports:

- Individual court units within existing tennis facilities.
- Player-owned community bookings.
- Community schedule retrieval.
- Booking creation and cancellation.
- Prevention of overlapping bookings.
- Standard daily scheduling hours.
- PostgreSQL persistence.
- Browser-based scheduling and player authentication.

## 3. Existing Application Foundation

The application uses FastAPI, Jinja2, SQLAlchemy, Psycopg,
PostgreSQL, Alembic, and GitHub Actions.

Existing court and court source records remain unchanged.

Development data includes DPR-listed facilities whose
public access and official operating hours are not
independently verified.

The application uses a standardized community scheduling
window rather than requiring individual facility operating
hours to be verified during local development.

## 4. Proposed Data Model

### courts

Existing facility-level records.

### court_units

- id
- court_id
- unit_number
- enabled

The combination of court_id and unit_number must be unique.

Unit numbers are logical application identifiers and do
not necessarily represent official physical court numbers.

### players

- id
- email
- password_hash
- display_name
- is_active
- created_at

Email addresses must be unique. Plaintext passwords must
never be stored.

### community_bookings

- id
- court_unit_id
- player_id
- starts_at
- ends_at
- status
- created_at
- cancelled_at

Bookings must reference existing players and court units.

## 5. Initial Scheduling Rules

Configurable MVP defaults:

- Booking duration: 60 minutes.
- Booking intervals: 30 minutes.
- Advance booking limit: 7 days.
- Maximum active future bookings per player: 3.
- Display timezone: America/New_York.
- Database timestamps: timezone-aware.
- Booking creation requires authentication.
- Cancellation requires booking ownership.
- Cancellation is permitted before the booking starts.
- Past bookings are prohibited.
- Overlapping confirmed bookings for the same court unit
  are prohibited.
- Cancelled bookings do not block future reservations.
- Adjacent bookings are permitted.
- Community bookings are free.

### 5.1 Standard Daily Scheduling Window

All enabled tennis court units use the following standard
community scheduling window:

- Opening time: 05:00 AM Eastern Time.
- Closing time: 08:00 PM Eastern Time.
- Operating days: Monday through Sunday.
- Scheduling window applies year-round.
- Earliest booking: 05:00 AM to 06:00 AM.
- Latest booking: 07:00 PM to 08:00 PM.

A booking must begin and end within the scheduling window
on the same local calendar day.

The backend must reject bookings that begin before
05:00 AM or end after 08:00 PM Eastern Time.

Daylight saving time must be handled through timezone-aware
datetime conversion using America/New_York.

The scheduling window is an application-defined assumption
and does not represent independently verified official
DPR operating hours.

### 5.2 Seasonal and Environmental Conditions

The application does not automatically adjust scheduling
hours based on:

- Sunrise.
- Sunset.
- Seasonal daylight changes.
- Weather conditions.
- Court lighting.

Players are responsible for determining whether their
selected playing time is suitable for these conditions.

No external sunrise, sunset, or weather API is required
for the initial implementation.

### 5.3 Court Access and Availability

Community scheduling does not guarantee:

- Physical court availability.
- Official public access.
- Court lighting.
- Suitable weather conditions.
- Exclusive use of a court.

Official facility restrictions, closures, permits, and
posted rules take precedence over community bookings.

Known closures or disabled court units must not accept
new community bookings.

Unknown official operating hours and reservation policies
must remain unknown in the court information records.

The standardized scheduling window must be presented
separately from official operating hours.

## 6. API Design

- GET /courts/{court_id}/units
- GET /courts/{court_id}/schedule
- POST /bookings/
- GET /bookings/me
- DELETE /bookings/{booking_id}

Expected response codes include 200, 201, 401, 403,
404, 409, and 422.

Protected endpoints must derive player identity from
authentication rather than trusting client-supplied IDs.

Booking creation must validate the standard daily
scheduling window before inserting a booking.

## 7. Concurrency and Data Integrity

Application-level validation must be supplemented by
database-level overlap protection.

PostgreSQL exclusion constraints and timestamp ranges
will be evaluated for confirmed community bookings.

The design must prevent two concurrent transactions from
committing overlapping bookings for the same court unit.

The booking limit must also be enforced safely under
concurrent requests.

Booking time ranges must use inclusive start times and
exclusive end times so that adjacent bookings are allowed.

## 8. Security Requirements

- Authentication and ownership authorization.
- Secure password hashing.
- Input validation.
- Server-side scheduling-window enforcement.
- Parameterized database queries.
- Transaction rollback.
- Booking limits and abuse prevention.
- CSRF protection for authenticated browser forms.
- Safe error handling and logging.
- Automated security scanning.
- Separate development and test databases.

## 9. Testing Requirements

Automated tests must cover:

- Valid booking creation.
- Invalid time ranges.
- Past booking rejection.
- Advance booking limits.
- Daily scheduling-window enforcement.
- Booking at the earliest permitted time.
- Booking at the latest permitted time.
- Rejection of bookings before 05:00 AM.
- Rejection of bookings ending after 08:00 PM.
- Rejection of bookings spanning multiple local dates.
- Daylight saving time handling.
- Duplicate and overlapping booking rejection.
- Adjacent bookings.
- Bookings on different court units.
- Concurrent booking attempts.
- Disabled court unit rejection.
- Booking cancellation.
- Ownership enforcement.
- Transaction rollback.
- Persistence across application restarts.

## 10. Frontend Presentation

The community scheduling interface must display:

- Standard scheduling hours: 05:00 AM to 08:00 PM.
- Eastern Time timezone information.
- Available community booking slots.
- Existing community bookings.
- Booking creation and cancellation controls.
- Scheduling and availability disclaimers.

The frontend must communicate that players are
responsible for evaluating daylight, weather, court
lighting, and actual physical court availability.

Community scheduling hours must not be presented as
verified official facility operating hours.

## 11. Implementation Sequence

Exercise 4: Architecture and business rules.

Exercise 5: SQLAlchemy models, Alembic migrations,
constraints, and database integration tests.

Exercise 6: Scheduling schemas, services, API endpoints,
scheduling-window validation, and conflict prevention.

Exercise 7: Player authentication and scheduling frontend.

Exercise 8: Player matching and match coordination.

Exercise 9: Complete local application acceptance testing.

## 12. Release Boundary

The application remains local-development only.

All planned core features must be implemented, integrated,
and successfully tested through the local browser interface
before beginning Phase 10 cloud deployment.

The standard community scheduling window is an intentional
MVP assumption that simplifies application development.

Independent facility verification and production data
publication remain separate release-readiness concerns.