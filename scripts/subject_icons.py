"""Small one-colour icons for the subject buttons on the Explore page.

Each icon is drawn on a 24 x 24 grid in "currentColor", so it takes the
button's text colour: red normally, white when the button turns red. The rock's
cracks are drawn in var(--icon-cut), which the stylesheet sets to the
button's background, so they look see-through.

Icons are matched to subjects by name (capitals don't matter). A subject with
no icon here just shows its name. To add one, add a line below with the
subject's name and its SVG shapes.
"""

S = 'fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"'
CUT = 'fill="none" stroke="var(--icon-cut)" stroke-linecap="round" stroke-linejoin="round"'

ICONS = {
    # fish swimming right
    "aquatic animals": (
        '<path d="M7 12C9.5 7.6 13 6 16.2 6 19.3 6 21.6 8.6 23 12 21.6 15.4 19.3 18 16.2 18 13 18 9.5 16.4 7 12Z"/>'
        '<path d="M1 6.5 8.2 12 1 17.5 2.9 12Z"/>'
    ),
    # beetle seen from above
    "bugs": (
        '<circle cx="12" cy="5.3" r="2.1"/>'
        '<ellipse cx="12" cy="8.9" rx="3.7" ry="2.1"/>'
        '<path d="M8.5 11.2H15.5C16.7 13.2 16.9 16.6 15.8 18.9 14.9 20.7 13.6 21.7 12 21.7 10.4 21.7 9.1 20.7 8.2 18.9 7.1 16.6 7.3 13.2 8.5 11.2Z"/>'
        f'<path {S} stroke-width="1.4" d="M8.6 12.6 5.2 11.2 4.4 8.6M8 15.6H4.6L3.6 17.8M8.5 18.6 6 20.2 5.6 22.6'
        'M15.4 12.6 18.8 11.2 19.6 8.6M16 15.6H19.4L20.4 17.8M15.5 18.6 18 20.2 18.4 22.6'
        'M10.9 3.7C10.2 2.6 9.2 2 7.9 1.9M13.1 3.7C13.8 2.6 14.8 2 16.1 1.9"/>'
    ),
    # songbird standing, facing right
    "birds": (
        '<circle cx="15.6" cy="7.6" r="3"/>'
        '<path d="M18.3 6.6 21.8 7.7 18.3 8.7Z"/>'
        '<path d="M13 8.6C17.4 9 18.6 12.8 16.7 15.4 14.8 17.9 10.6 18.1 8.1 16.6L2.2 19.8 5.4 14.6C6 11 9 8.4 13 8.6Z"/>'
        f'<path {S} stroke-width="1.3" d="M11 17.3 10.6 21.4M13.4 17.4 13.8 21.4M8.9 21.4H12M12.6 21.4H15.6"/>'
    ),
    # six-armed snowflake
    "winter": "".join(
        f'<path {S} stroke-width="1.6" transform="rotate({a} 12 12)" d="M12 12V1.8M9.2 4 12 6.8 14.8 4"/>'
        for a in range(0, 360, 60)
    ),
    # young shoot with two leaves
    "plants": (
        f'<path {S} stroke-width="1.7" d="M12 21.5V10.5M7 21.8H17"/>'
        '<path d="M12 15C7.8 15.3 4.3 12.6 3.8 8 8.4 8 11.6 10.6 12 15Z"/>'
        '<path d="M12 11.2C12.3 6.6 15.6 3.2 20.4 3.4 20.4 8 16.6 11.2 12 11.2Z"/>'
    ),
    # a boulder with cracks across its faces
    "geology & landscapes": (
        '<path d="M2.5 19.5 5 11.2 9.8 6.4 16 5.4 20.8 9.4 22 18.4 19.8 20.6H4Z"/>'
        f'<path {CUT} stroke-width="1.1" d="M5 11.2 13 12.8 20.8 9.4M13 12.8 12 20.6M9.8 6.4 13 12.8"/>'
    ),
    # DNA double helix
    "evolution": (
        f'<path {S} stroke-width="1.9" d="M7 2C7 7 17 7 17 12S7 17 7 22M17 2C17 7 7 7 7 12S17 17 17 22"/>'
        f'<path {S} stroke-width="1.2" d="M9.4 5H14.6M9.4 9H14.6M8.2 12H15.8M9.4 15H14.6M9.4 19H14.6"/>'
    ),
    # standing figure, arms angled down, like a washroom sign
    "humans": (
        '<circle cx="12" cy="3.9" r="2.6"/>'
        '<rect x="8.4" y="7.4" width="7.2" height="8" rx="1.8"/>'
        f'<path {S} stroke-width="2.3" d="M9.2 8.8 4.9 14.6M14.8 8.8 19.1 14.6"/>'
        f'<path {S} stroke-width="2.8" d="M10.5 14.5V21.6M13.5 14.5V21.6"/>'
    ),
    # beaver on all fours, facing right, with its flat tail behind
    "mammals": (
        '<path d="M6.5 16C6.4 11.4 9.4 8.2 13.6 8.2 16.2 8.2 17.8 9.2 19 10.3 20.6 10.4 22.2 11.4 22.8 13 23 13.9 22.4 14.5 21.3 14.5L19.3 14.7'
        'C18.8 16.5 17.3 17.4 15.9 17.5L16.2 19.2H13.5L13.3 17.6H10.4L10 19.2H7.3L7.5 17.4C7 17.1 6.6 16.6 6.5 16Z"/>'
        '<circle cx="17.7" cy="9.2" r="1.1"/>'
        '<path d="M7.4 15.2C5.4 14.4 2.6 14.6 1.4 15.9.4 17 .9 18.4 2.6 18.6 4.6 18.8 6.6 18 7.6 16.8Z"/>'
    ),
}


def icon(name):
    """The icon for a subject as inline SVG, or "" if it has none."""
    shapes = ICONS.get(name.strip().lower())
    if not shapes:
        return ""
    return (f'<svg class="subject-icon" viewBox="0 0 24 24" fill="currentColor" '
            f'aria-hidden="true" focusable="false">{shapes}</svg>')
