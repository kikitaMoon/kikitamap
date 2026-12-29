// Upcoming events from Google Calendar, refreshed every minute.
const calendar = JSON.parse(document.querySelector('#calendar-config').textContent);
const list = document.querySelector('.event-list');
const hour = 60 * 60 * 1000;

function address() {
  const now = Date.now();
  const url = new URL(`https://www.googleapis.com/calendar/v3/calendars/${encodeURIComponent(calendar.calendar_id)}/events`);
  url.search = new URLSearchParams({
    key: calendar.api_key,
    orderBy: 'startTime',
    singleEvents: true,
    maxResults: 250,
    timeMin: new Date(now - calendar.hours_before * hour).toISOString(),
    timeMax: new Date(now + calendar.hours_after * hour).toISOString(),
  });
  return url;
}

function distance(start) {
  const words = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });
  const hours = (start - Date.now()) / hour;
  if (Math.abs(hours) < 1) return words.format(Math.round(hours * 60), 'minute');
  if (Math.abs(hours) < 24) return words.format(Math.round(hours), 'hour');
  return words.format(Math.round(hours / 24), 'day');
}

function add(parent, tag, className, text) {
  const node = Object.assign(document.createElement(tag), { className, textContent: text });
  parent.append(node);
  return node;
}

// All-day events carry a date without a time; read it in the visitor's own time zone.
const moment = ({ dateTime, date }) => new Date(dateTime || `${date}T00:00`);

function show(event) {
  const start = moment(event.start);
  const end = moment(event.end);
  const format = { weekday: 'short', hour: '2-digit', minute: '2-digit' };
  const section = add(list, 'section', 'event', '');
  const title = add(section, 'h2', 'event-summary', `${event.summary || ''} `);
  const now = Date.now();
  add(title, 'span', 'event-relative-time', start <= now && end > now ? 'now' : distance(start));
  add(section, 'span', 'event-details', `${start.toLocaleTimeString([], format)} – ${end.toLocaleTimeString([], format)}`);
  if (calendar.show_location && event.location) add(section, 'span', 'event-details', event.location);
  if (event.description) add(section, 'span', 'event-details', event.description.replace(/<[^>]+>/g, ' '));
}

async function load() {
  try {
    const response = await fetch(address());
    if (!response.ok) throw new Error(`Google Calendar: ${response.status}`);
    const { items = [] } = await response.json();
    list.replaceChildren();
    items.forEach(show);
    if (!items.length) add(list, 'p', 'event-status', 'No events in the next few days.');
  } catch (error) {
    console.warn(error);
    if (!list.children.length) add(list, 'p', 'event-status', 'The calendar is not available.');
  }
}
load();
setInterval(load, 60 * 1000);
