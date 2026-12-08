# Portal Foundation

A proposed reusable foundation for creating property and company portals without building each one from scratch. Each portal could have its own branding, features, and access permissions while sharing the same underlying tools.

**Status:** Planning only. Uploads, portals, and integrations have not been built yet.

## What we want to support

- Organize information by organization, property, and equipment. A property can have multiple controllers.
- Accept spreadsheets, documents, images, and map links, with room for other useful formats later.
- Let a user describe a portal in a prompt, then use uploaded information to populate it.
- Preview imports before saving, match records, and flag missing information or possible duplicates.
- Provide each organization or property with a portal link and restrict access to authorized users.

## How information might flow

1. Gather information from spreadsheets, cloud drives, maps, and manufacturer exports or links.
2. Upload files or provide links, and review how the information will be organized.
3. Confirm the import before it is saved and made available in a portal.
4. Update shared information as needed, with each portal showing only the information its users are authorized to see.

One possible starting format is a spreadsheet with separate property and controller tabs, linked by a property ID. Actual upload formats and the import process still need to be designed.

## Connections to explore

- **Technician Portal:** Explore whether it can serve as the central place to collect and maintain shared property and equipment information.
- **Atlas GIS:** Start with links to maps; investigate embedding or data integration if supported.
- **Manufacturer portals and cloud drives:** Start with links and available exports. Investigate synchronization only where supported and appropriate.

The existing systems and their capabilities need to be reviewed before choosing how to integrate them. Links to external services may require their own permissions.

## Privacy and security

Customer data and uploaded files should be stored in appropriate secure storage, not committed to this repository. Do not commit passwords, API keys, or other credentials. Portal access and data separation must be designed and enforced before real customer information is used.

## Suggested first steps

1. Review the existing Technician Portal and available Atlas GIS sharing and export options.
2. Define the information a property and its equipment need, along with a simple spreadsheet template.
3. Design a safe upload and review process, then test it with sample data before using real customer information.
