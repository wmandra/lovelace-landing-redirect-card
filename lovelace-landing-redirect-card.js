// landing-redirect-card
// Redirects the dashboard to another view or dashboard as soon as the card is
// shown. Put it alone on a dashboard's first view and use a visibility rule to
// decide when it applies, for example only on small screens. The card takes no
// space, except in edit mode where it shows a one-line note.
//
// Config:
//   type: custom:landing-redirect-card
//   redirect_url: /lovelace/rooms   # required: path to open, a view of this
//                                   #   dashboard or a different dashboard
//   redirect_delay: 100             # optional: milliseconds to wait, default 100
//   visibility:                     # optional: standard card visibility rules
//     - condition: screen
//       media_query: "(max-width: 768px)"
//
// No redirect happens in edit mode, while the card is hidden by a visibility
// rule, or when the current page already is redirect_url.

const DEFAULT_DELAY = 100; // ms: lets the view and its visibility rules settle
const RETRY_AFTER = 1000; // ms to wait before trying again after a skipped redirect

// "/a/b/" and "a/b" both become "/a/b"; the root becomes "/".
const normalize = (path) => "/" + String(path).trim().replace(/^\/+|\/+$/g, "");

class LandingRedirectCard extends HTMLElement {
	constructor() {
		super();
		this.attachShadow({ mode: "open" });
		this.shadowRoot.innerHTML = `
			<style>
				:host { display: block; }
				.note {
					padding: 8px 16px;
					color: var(--secondary-text-color);
					font-size: 14px;
				}
			</style>
			<div class="note" hidden></div>`;
		this._note = this.shadowRoot.querySelector(".note");
		this._timer = null;
		this._retryAt = 0;
	}

	setConfig(config) {
		const url = config && config.redirect_url;
		if (typeof url !== "string" || !url.trim()) {
			throw new Error("landing-redirect-card: 'redirect_url' is required.");
		}
		const delay = config.redirect_delay === undefined ? DEFAULT_DELAY : Number(config.redirect_delay);
		if (!Number.isFinite(delay) || delay < 0) {
			throw new Error("landing-redirect-card: 'redirect_delay' must be 0 or more (milliseconds).");
		}
		this._config = { ...config, redirect_url: url.trim(), redirect_delay: delay };
		this._target = normalize(url);
		this._updateNote();
		this._schedule();
	}

	set hass(hass) {
		this._hass = hass;
		this._updateNote();
		this._schedule();
	}

	connectedCallback() {
		this._updateNote();
		this._schedule();
	}

	disconnectedCallback() {
		clearTimeout(this._timer);
		this._timer = null;
	}

	getCardSize() {
		return 0;
	}

	getGridOptions() {
		return { columns: "full", rows: "auto" };
	}

	_isEditing() {
		const root = document.querySelector("hui-root");
		const panel = document.querySelector("ha-panel-lovelace");
		const lovelaceEditMode =
			root?.lovelace?.editMode ||
			panel?.lovelace?.editMode;

		const editorDialog = document.querySelector("hui-dialog-edit-card");
		const urlEditMode = new URLSearchParams(window.location.search).get("edit") === "1";

		return Boolean(
			lovelaceEditMode ||
			editorDialog ||
			urlEditMode
		);
	}

	_atTarget() {
		return normalize(window.location.pathname) === this._target;
	}

	// Edit mode shows the card even when a visibility rule would hide it, so a
	// short note keeps it visible and selectable there.
	_updateNote() {
		if (!this._config) return;
		const editing = this._isEditing();
		this._note.hidden = !editing;
		if (editing) {
			this._note.textContent =
				`Landing redirect to ${this._target} after ${this._config.redirect_delay} ms. ` +
				"Redirects are paused while editing.";
		}
	}

	_schedule() {
		// A timer already pending means the first call wins. Restarting it on
		// every hass update could starve the redirect on a busy system.
		if (
			!this.isConnected ||
			!this._config ||
			!this._hass ||
			this._timer ||
			Date.now() < this._retryAt ||
			this._atTarget()
		) {
			return;
		}
		this._timer = setTimeout(() => {
			this._timer = null;
			this._redirect();
		}, this._config.redirect_delay);
	}

	_redirect() {
		if (!this.isConnected || !this._config || this._atTarget()) return;
		// Skipped redirects are retried on a later hass update, at most once per
		// RETRY_AFTER, so a hidden card does not cost a check on every update.
		const hidden = typeof this.checkVisibility === "function" && !this.checkVisibility();
		if (hidden || this._isEditing()) {
			this._retryAt = Date.now() + RETRY_AFTER;
			return;
		}
		window.history.replaceState(null, "", this._target);
		window.dispatchEvent(
			new CustomEvent("location-changed", { detail: { replace: true } })
		);
	}

	static getConfigForm() {
		return {
			schema: [
				{ name: "redirect_url", required: true, selector: { text: {} } },
				{
					name: "redirect_delay",
					selector: { number: { min: 0, step: 50, unit_of_measurement: "ms", mode: "box" } },
				},
			],
		};
	}

	static getStubConfig() {
		return { redirect_url: "", redirect_delay: DEFAULT_DELAY };
	}
}

if (!customElements.get("landing-redirect-card")) {
	customElements.define("landing-redirect-card", LandingRedirectCard);
}

window.customCards = window.customCards || [];
window.customCards.push({
	type: "landing-redirect-card",
	name: "Landing Redirect Card",
	description: "Redirects to another view or dashboard when shown. Pair it with a visibility rule.",
});
