# Landing Redirect Card

A Home Assistant dashboard card that sends the user to another view, or to
another dashboard, as soon as it is shown. Combined with the card's visibility
rules it can pick a landing page by screen size.

Home Assistant lets each user choose a default dashboard, but not a default
view inside it. This card fills that gap: one dashboard can open on *Overview*
for desktops and tablets and on *Rooms* for phones.

> **Status:** early release. Options may change between versions.

## How it works

Put the card alone on the dashboard's first view. When the card is displayed it
waits `redirect_delay` milliseconds and then opens `redirect_url`. The card takes
no space on the page.

Use the standard `visibility` rules to control when the card is displayed. A
card that is hidden by a rule does not redirect.

The redirect is skipped when:

- the dashboard is in edit mode, where the card shows a one-line note instead,
- the card is hidden by a visibility rule,
- the current page already is `redirect_url`, which also prevents loops.

The redirect replaces the current history entry, so the Back button does not
return to the landing view.

## Installation

### HACS (custom repository)

1. In HACS, add `https://github.com/wmandra/lovelace-landing-redirect-card` as a
   custom repository with the dashboard (frontend) category.
2. Install **Landing Redirect Card** and reload the browser.

### Manual

1. Copy `lovelace-landing-redirect-card.js` into your `config/www/` folder.
2. Add it as a dashboard resource of type *JavaScript module*:
   `/local/lovelace-landing-redirect-card.js`.

## Configuration

| Option | Default | Description |
| --- | --- | --- |
| `redirect_url` | required | Path to open, for example `/lovelace/rooms`. It can be another view of the same dashboard or a different dashboard. A missing leading slash or a trailing slash is fine. |
| `redirect_delay` | `100` | Milliseconds to wait before redirecting. |

### Example: phones land on Rooms

On the dashboard's first view (the one desktops and tablets should see), add:

```yaml
type: custom:landing-redirect-card
redirect_url: /lovelace/rooms
visibility:
  - condition: screen
    media_query: "(max-width: 768px)"
```

On a wide screen the card is hidden and the view shows normally. On a phone
the card is displayed and moves the user to the Rooms view.

The same pattern works the other way round: put the card on the view that
phones see first, and show it only on wide screens.

### Things to know

- The card runs whenever its view is displayed, not just when the dashboard
  first opens. On a phone with the example above, choosing the first view from
  the navigation sends the user to Rooms again. Give the first view a role that
  is fine with that, such as a landing view that is hidden from navigation.
- Visibility rules only hide the card on screen, so the redirect decision
  relies on the browser reporting the card as hidden. Keep the card on a view
  by itself, so there is nothing else to see if a redirect does not happen.
- In edit mode visibility rules are ignored by Home Assistant and the card
  shows a note. Redirects stay off until you leave edit mode.

## Development

The browser tests use Playwright with a stubbed `hass` object:

```sh
pip install playwright
playwright install chromium
python tests/test_card.py
```

## License

[MIT](LICENSE)

---

Developed with the assistance of Claude.ai.
