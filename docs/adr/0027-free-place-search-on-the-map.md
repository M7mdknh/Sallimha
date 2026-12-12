# ADR-0027: Finding a place on the map, for free

- Status: accepted by the owner on 2026-12-13.
- The owner's words: "I want (only if possible for free) to be able to search from the map, because it is almost
  impossible for me to find a place in that big map."
- Amends ADR-0019's location amendment. That map searched OpenStreetMap's Nominatim worldwide, only on pressing
  Search, and refused Google Maps share links.

## Decision
Three free ways, no Google Maps Platform key, billing account or card:

1. **Suggestions while typing** from Photon (photon.komoot.io).
   - A free service built on OpenStreetMap data, designed for search-as-you-type.
   - It asks after a short pause (450 ms, so not one request per letter), from 3 characters.
   - It is limited to Saudi Arabia and centred on the map's current view, so nearby places come first.
   - Each suggestion shows its name, then its district and city. A tap sets the pin.
2. **A Google Maps link, the app's Share link included.**
   - A full link is read in the browser, with the place's own pin (`!3d…!4d…`) preferred over the view's centre.
   - A share link (`maps.app.goo.gl/…`) goes to `POST /api/maps/resolve` (admins). The server makes one request to
     Google's short-link host and reads the redirect's address without following it. No Google API is called.
   - **Safety:** only `maps.app.goo.gl` and `goo.gl/maps` are ever requested, over HTTPS, with a 5-second timeout and
     no body read.
     - Every address after a redirect must be Google's, or the link is refused.
     - A consent page in between, seen from EU-hosted servers, is read from its `continue` parameter, never
       requested.
3. **Nominatim on Search, as a second source** when Photon finds nothing, now limited to Saudi Arabia (`countrycodes=sa`).

"Use my location" and tapping the map are unchanged.

## Consequences
- What the admin types goes to komoot (Photon) or OpenStreetMap (Nominatim). It is a place name; no customer data
  is sent. The map's attribution credits OpenStreetMap and Photon.
- Free services have fair-use limits and no guarantee. If they are down, links, "lat, lng", the current location and
  tapping the map still work.
- **BLOCKED until observed:** a real share link from the Google Maps app resolved on the deployed server (Vercel,
  Frankfurt), including the consent-page case.
