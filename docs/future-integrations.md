# Future integration points

No integrations are implemented in Phase 1. The versioned JSON data format and stable IDs are intended to make later integration possible without making this repository dependent on any one application.

- **Technician Portal:** A future consumer of explicitly approved reference records. It should not be the owner or sole source of this foundation's data.
- **Microsoft OneDrive:** Consider controlled import/export after reviewing the archive, permission model, and available APIs. Do not implement synchronization yet.
- **Atlas GIS:** Begin with user-reviewed map references. Embedding maps or syncing features requires confirming supported sharing, API access, coordinate sensitivity, and permissions.
- **Manufacturer documentation:** Store references and exact model/variant/firmware/revision context, subject to licensing and access restrictions. Do not copy proprietary manuals into this public repository.
- **Cloudflare-hosted applications and property portals:** Could consume approved, versioned data later. Public static content must not contain restricted records.
- **Source-grounded troubleshooting:** A future service may retrieve reviewed findings with provenance and limitations. It must not treat historical claims or unapproved sources as confirmed advice.

Before any integration, define authorization, tenant isolation, auditing, data retention, error handling, and privacy requirements. Hiding fields in a user interface is not an access-control strategy.
