# API v2

The portal uses a redesigned API
(see [adr 0008](https://github.com/conveyordata/data-product-portal/blob/main/docs/adr/0008-api-redesign.md)).


The new V2 api has the following advantages:
- Renamed the endpoint to match our new naming scheme that was already applied in the frontend, this reduces confusion
- Smaller return objects result in faster responses

The old API was deprecated in the 0.5.0 release and removed in the 0.6.0 release.
