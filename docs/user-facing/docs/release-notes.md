---
sidebar_position: 200
---

# Release Notes

## Unreleased

### breaking changes

- **[API/SDK/UI]**: Linking a Technical Asset to an Output Port of the same Data Product no longer needs approval. Anyone with the Link Technical Asset permission (`DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK`, formerly Request Technical Asset Link) links it at once. The `approve_link_request` and `deny_link_request` endpoints, their SDK and CLI functions, the Accept Technical Asset link permission (`OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST`) and the Remove Technical Asset link permission (`OUTPUT_PORT__REVOKE_TECHNICAL_ASSET_LINK`) are removed; the upgrade takes both permissions out of every role. Unlinking still needs Remove Access to Output Port (`DATA_PRODUCT__REVOKE_OUTPUT_PORT_ACCESS`) on the Data Product, as before; the Remove Technical Asset link permission only showed the button. The `add` response only carries `link_id`, links no longer have a `status`, and Technical Asset links no longer appear in pending actions or my requests. The upgrade deletes links that were still pending or denied, and keeps one link per Technical Asset and Output Port.
- **[Plugins]**: Plugins no longer decide whether their Technical Asset type is shareable: `shareable` is removed from `PlatformMetadata`, and a plugin that still sets it is ignored. An admin now chooses it per type under **Settings → Access Policy → Consumer Access**. The upgrade sets the Parameter Store type to None (not shareable) and every other type to All, including a type from your own plugin that set `shareable=False`: set such a type to None under Consumer Access after upgrading. Types from plugins added later also start on All. See [Adding integrations](./developer-guide/adding-integrations.md).
- **[API/SDK]**: `GET /api/v2/plugins` returns `allowed_consumers` (`none`, `data_products_and_explorations`, `identities` or `all`) for each plugin instead of `shareable`.
- **[API/SDK]**: `GET .../input_ports` on an Output Port can now list users and groups: for them `consuming_abstract_data_product_id` and `consuming_abstract_data_product` are empty and `consuming_identity_id` and `consuming_identity` are set. Update the SDK or CLI before granting users or groups access, as older clients expect the Data Product fields. A handler built directly on the SDK's `AbstractEventHandler` must implement `on_identity_input_port_event`.
- **[API/SDK]**: Output Port requests in `GET /api/v2/users/current/pending_actions` and `GET /api/v2/users/current/my_requests` can now be for a user: for them `consuming_abstract_data_product_id` and `consuming_abstract_data_product` are empty and `consuming_identity_id` and `consuming_identity` are set. Update the SDK or CLI with the portal, as older clients expect the Data Product fields.

### features

- **[API/SDK/UI]**: You can request access to Output Ports for yourself, without a Data Product or Exploration. The cart has a third choice, **I want access for myself**, which is greyed out when no Output Port in the cart allows it. Output Ports you already have access to, or have an open request for, are skipped. An Unrestricted Output Port gives access at once, a Restricted one needs approval unless your role lets you approve requests for it yourself, and an Invite only one can't be requested. The access is permanent. `POST /api/v2/identities/input_ports` does the same for your own user id, and `POST .../input_ports/approve` and `.../deny` take `consuming_identity_id` instead of `consuming_data_product_id`, and need exactly one of the two.
- **[API/UI]**: Admins choose per Technical Asset type who may consume its Technical Assets: All, None, Users and groups, or Data Products and Explorations, under **Settings → Access Policy → Consumer Access** or with `PUT /api/v2/configuration/allowed_consumers/{technical_asset_type}`, which needs the Manage configuration permission. Technical Assets of a type set to None can't be linked to an Output Port. Who may consume an Output Port follows from its Technical Assets: only consumers every type allows, so combining a type for Data Products and Explorations with a type for Users and groups allows no one. The Output Port and Technical Asset pages show this as Allowed Consumers, and cards and Technical Asset lists show an Allowed Consumers tag unless everyone may consume. Requests, direct grants and renewals by Data Products and Explorations are refused with a 409 when the Output Port doesn't allow them, and so are linking a Technical Asset and changing a type's setting when that would cut off current or pending consumers; the error names up to five consumers you can see and counts the rest. `GET /api/v2/data_products/{id}/output_ports/{output_port_id}` returns `allowed_consumers`.
- **[API/SDK]**: An Output Port owner can grant a user or group access to an Output Port that allows Users and groups, and revoke it: `POST .../input_ports/grant` and `.../revoke` take `consuming_identity_id` instead of the Data Product field, and need exactly one of the two. Machine users are refused; they consume through a Data Product. These grants are permanent, the Output Port's team and the user or the group's members are notified (except whoever made the change), and the history shows them. Users and groups granted directly also get the Output Port's announcements. Linking a Technical Asset or changing a type's setting that would cut off users or groups is refused like it is for Data Products. Deleting a group removes its access.
- **[UI]**: Add consumer on an Output Port's Consumers tab searches Data Products, Explorations, groups and people in one list, and grants all selected consumers at once. Kinds the Output Port doesn't allow are greyed out. The Consumers tab lists users and groups, and Revoke Access works for them.
- **[Provisioning]**: Requesting, granting, denying, revoking and removing access for a user or group sends the new `identity_input_port.event` webhook with `consuming_identity_id`, `consuming_identity_type` (`user` or `group`), `output_port_id` and `producing_data_product_id`. `input_port.event` is unchanged. The event says that something changed, not that access was given: check the status of the Input Port before you give access. The SDK's `ReconcileEventHandler` reconciles the producing Data Product for it. Make sure your provisioner handles this event before anyone grants users or groups access: Portal records the grant whether or not the platform acts on it.
- **[Marketplace]**: Each card lists its first two Output Ports by name, each with its own **Add to cart** button. When a Data Product has more Output Ports, the button next to **+N more** opens a dialog to pick the Output Ports.
- **[UI]**: Success colours across the portal, such as success buttons, tags, alerts and status badges, use a darker green, `#03753E`, harmonised with the primary colour so white text on it stays readable.

### bugfixes

- **[Deployment]**: Upgrading an existing database with Technical Assets no longer fails on a missing `users.deactivated_at` column while calculating Data Product search embeddings.
- **[Plugins]**: Discovering the Conveyor plugin no longer fetches Conveyor's OIDC signing keys when portal OIDC is enabled, preventing an unrelated HTTP error from blocking startup and database migrations. Conveyor authentication uses `CONVEYOR_API_KEY` and `CONVEYOR_SECRET` independently of portal authentication.
- **[MCP]**: Reading the `data-product://{id}` and `output-port://{id}` resources no longer fails. They no longer list an owner; use the `get_resource_roles` tool for that. The Output Port resource shows `*Redacted*` as the name of a Hidden Data Product you can't see.
- **[SDK]**: `ReconcileManager` waits for the exponential backoff delay before retrying a failed reconcile, instead of retrying immediately. A long run of failures (1025 with the default settings) no longer stops the worker, so other resources keep reconciling. An event for a resource that is being reconciled now runs `default_delay` after it arrived, or as soon as the reconcile finishes if that is later, instead of always as soon as the reconcile finishes.
- **[API]**: Posting or replacing a data quality summary in which two Technical Assets have the same name returns a 400 with "Duplicate technical asset names in the summary", instead of a 400 that showed the raw database error.
- **[UI/Plugins]**: Text fields and checkboxes in the Technical Asset form are read-only when the plugin sets `disabled`, or, for text fields, when `use_namespace_when_not_source_aligned` fills them in. Before, only dropdowns and radio buttons were. All plugin fields, including dropdowns and radio buttons, are now also locked while the form is loading or the Technical Asset is being created.
- **[UI]**: The access mode dropdown in the cart only lists the access modes of the Output Port. Before, it listed every access mode configured in the portal. If the cart holds an access mode that the Output Port does not have, you pick a valid one before you can submit.
- **[API/SDK/CLI]**: Updating the access duration configuration with `days` or `alternative_days` below 1 returns a 422. Before, these values were accepted: a time-bound grant approved with a negative value was already expired, and one with zero expired at the end of the day. Values that are already stored are not changed: check them under **Settings → Access Policy → Access Durations**.

## 0.9.0

This migration can take some time, depending on the amount of Data Products present, as embeddings are calculated for every Data Product.

### breaking changes

- **[Auth]**: Without `OIDC_AUDIENCE`, as with Cognito, the backend only accepts access tokens whose `client_id` is `OIDC_CLIENT_ID`. Before, a token issued to any other app client of the same user pool was accepted. Deployments whose frontend, scripts or pipelines get tokens from another app client must switch them to `OIDC_CLIENT_ID`. See [Cognito setup](./developer-guide/authentication.md#cognito-setup).
- **[API/SDK]**: Deleting a user deactivates them instead of removing the row, so deleting a user who requested, decided or owns something no longer fails. A deactivated user can't sign in or call the API (403) and keeps their role assignments, requests and ownership. `POST /api/v2/users/{id}/reactivate` gives back their access, and `GET /api/v2/users` leaves deactivated users out unless `include_deactivated=true`. Users responses include `deactivated_at`. See [Deactivating Users](./developer-guide/rbac.md#deactivating-users) and [ADR-0029](https://github.com/conveyordata/data-product-portal/blob/main/docs/adr/0029-deactivate-and-anonymise-identities.md).
- **[Auth]**: With the default `OIDC_IDENTITY_SOURCE=userinfo`, a first sign-in is refused when the identity provider has not verified the user's email (`email_verified` is not true), also when a portal user created before their first sign-in has that email, and when no portal user has it yet. Deployments whose provider doesn't verify emails, such as a Cognito user pool with SAML users or admin-created users, set `OIDC_TRUST_UNVERIFIED_EMAIL=true` to keep signing these users in. That setting treats every email as verified, so with `access_token` (Entra ID) it also links a first sign-in to an existing user with the same email. See [Authentication](./developer-guide/authentication.md#linking-to-an-existing-user).
- **[API/SDK/MCP]**: Output Port search is removed now that the marketplace searches Data Products. `GET /api/v2/search/output_ports` is replaced by `GET /api/v2/output_ports`, which lists the Output Ports you can see sorted by name, takes `assignment_filter` but no `query` or `limit`, and returns `GetOutputPortsResponse`. Use `GET /api/v2/search/data_products` to search for Data Products. The MCP tool `search_output_ports` is removed: `search_data_products` now ranks Data Products by semantic search, lists their Output Ports and no longer takes `domain_id` or `status`.
- **[API/SDK/UI]**: Becoming admin is now the Become admin permission on a global role, held directly or through a group, instead of a setting per user. The Admin role now carries that permission: holding it lets you become admin, it no longer makes you admin. The upgrade adds everyone who could become admin to a new Platform admins group, which holds the Admin role. An existing group with external id `portal-platform-admins` is reused: its members may become admin, and its global role is replaced by Admin. `PUT /api/v2/users/set_can_become_admin` (`SetCanBecomeAdmin` in the CLI's `pkg/api`), `can_become_admin` in user responses and the Can become admin column on the People page are removed, and global role assignment requests no longer accept `"admin"` as `role_id`. Only an admin can grant or take away the permission; anyone else gets a 403 (see [Who May Become Admin](./developer-guide/rbac.md#who-may-become-admin) and [Recovering admin access](./developer-guide/rbac.md#recovering-admin-access)).
- **[API/SDK]**: The admin endpoints moved to `/api/v2/authz/admin`: `POST` becomes admin and `DELETE` revokes, replacing `POST /api/v2/authz/role_assignments/global/become_admin` and `/revoke_admin`, which are removed and now return 405 Method Not Allowed, and the SDK functions moved to `api.authorization`, where `is_admin` is now `get_admin_elevation` (`IsAdmin` is now `GetAdminElevation` in the CLI's `pkg/api`). Becoming admin rejects an expiry more than one hour away with a 400. The Portal UI asks for 10 minutes and is unaffected.
- **[API/SDK]**: Anyone who is admin while the upgrade runs drops back and becomes admin again afterwards. Admin status now lives only in the database and is checked there whenever Casbin denies a request, so an elevation ends at its expiry on every backend replica, without a background task. User responses no longer contain `admin_expiry`; use `GET /api/v2/authz/admin`, which now returns `elevation` (`none`, `temporary` or `permanent`) and `expiry` instead of `is_admin` and `time`; its SDK model `IsAdminResponse` is now `AdminElevationResponse`. Only the system account stays a permanent admin: users who still held the Admin role, directly or through a group, are made eligible to become admin instead. Groups and machine users holding it are no longer admin.
- **[API/SDK]**: Data Product and Global Role assignments now accept users, groups and machine users. Data Product Owner assignments require a user. Replace `user_id` with `identity_id` in request bodies and list filters, and read `identity` instead of `user` in assignment responses. The `data_product_role_assignment.event` webhook payload also replaces `user_id` with `identity_id`.
- **[API/UI]**: Every Technical Asset type with access modes has a default access mode, and the single access mode option is gone. A new Technical Asset of such a type needs at least one access mode: the form preselects the default, and an API request without `access_mode_ids` is rejected with a 400 instead of creating the Technical Asset without access modes. The upgrade makes the oldest access mode of each type its default. Existing Technical Assets without access modes are unchanged. See [Technical assets - Access modes](./concepts/technical-assets.md#access-modes).
- **[API/SDK]**: Requests in `/api/v2/users/current/pending_actions` and `/api/v2/users/current/my_requests` no longer embed the owning Data Product in `technical_asset`, so a Hidden Data Product is not exposed to approvers who can't see it. Use `technical_asset.owner_id` instead. The SDK model `OwnedTechnicalAsset` is removed.
- **[API/SDK]**: Business-rule rejections no longer return a 422, which the SDK and CLI read as a list of validation errors and failed to parse. Deciding a Data Product, Output Port or Global role assignment, or a Technical Asset link request, that was already decided returns a 409. Approving a request without a role, uploading a data contract that is not valid YAML or not a mapping, and an invalid environment configuration of a Technical Asset return a 400; the last keeps its list of `environment_id`, `field` and `message`. A 422 now always lists validation errors.
- **[API]**: Date-times in API responses and in webhook event data now carry their timezone and are always UTC, for example `2026-12-02T10:30:00Z` instead of `2026-12-02T10:30:00`, as the `date-time` format in the OpenAPI spec requires. Clients that append their own `Z` must stop doing so. Clients that parse the value as RFC3339 or ISO 8601 need no change, and request bodies still accept both forms.
- **[API/SDK]**: A Technical Asset's namespace only has to be unique among Technical Assets of the same Technical Asset Type in its Data Product, so for example an S3 and a Parameter Store Technical Asset can share one. `GET /api/v2/resource_names/validate` with `model=technical_asset` now requires `technical_asset_type` next to `data_product_id`: it returns a 400 when either is missing or the Technical Asset Type is unknown, where a missing `data_product_id` used to return a 500. Existing namespaces are not changed. See [Technical assets - Namespace](./concepts/technical-assets.md#namespace).
- **[API/SDK]**: Domain roles can only hold domain actions. Creating or updating a domain role with any other action returns a 400, and the upgrade removes every other action from existing domain roles, which had no effect so far. `AbstractEventHandler` has a new abstract method `on_domain_role_assignment_event`; handlers that subclass it directly, instead of `ReconcileEventHandler`, must implement it.
- **[API/SDK/CLI]**: Changing a Data Product's Domain has its own endpoint, `PUT /api/v2/data_products/{id}/domain` with `domain_id` in the body. It requires `DATA_PRODUCT__UPDATE_PROPERTIES` on the Data Product and `DOMAIN__CREATE_DATA_PRODUCT` on the target Domain. `PUT /api/v2/data_products/{id}` no longer changes the Domain: it accepts a `domain_id` equal to the current Domain and rejects any other with a 400, so clients that changed the Domain there must call the new endpoint. See [ADR-0031](https://github.com/conveyordata/data-product-portal/blob/main/docs/adr/0031-domain-roles.md).

### features

- **[API/SDK]**: Creating a Data Product or Exploration checks the Domain it is created in. These actions, formerly `GLOBAL__CREATE_DATAPRODUCT` and `GLOBAL__CREATE_EXPLORATION`, keep their values and are renamed to `DOMAIN__CREATE_DATA_PRODUCT` and `DOMAIN__CREATE_EXPLORATION`. A domain role holding one allows it in that Domain; a global role holding it, such as Everyone, still allows it in every Domain. The domain Owner role holds both.
- **[API/SDK/UI]**: `GET /api/v2/configuration/domains` takes an optional `action`, the number of a domain action such as `action=102` for `DOMAIN__CREATE_DATA_PRODUCT`, and then lists only the Domains where you hold it, leaving out Domains being deleted; any other action returns a 400. The Data Product and Exploration create forms list only the Domains you may create in and preselect the only one. The Data Product edit form lists the Domains you may move it to, plus its current Domain. The Create Data Product buttons in Product Studio are enabled when there is at least one, and explain why when there is none.
- **[Email]**: Customize the closing line of notification emails with `EMAIL_OUTRO` or the Helm `email_outro` value. The default remains "Made with ❤️ by Dataminded." An empty backend `EMAIL_OUTRO` omits the line; an empty Helm value uses the default.
- **[API/SDK]**: Domain roles can be assigned to users, groups and machine users on a Domain through `/api/v2/authz/role_assignments/domain`, and group members inherit them. A built-in domain Owner role, for users only, lets its holders manage the domain role assignments of their Domain through the new `DOMAIN__CREATE_USER`, `DOMAIN__UPDATE_USER` and `DOMAIN__DELETE_USER` actions. Assignments emit a `domain_role_assignment.event` webhook, which `ReconcileEventHandler` acknowledges without reconciling, and deleting a Domain, group or machine user removes its domain role assignments. See [ADR-0031](https://github.com/conveyordata/data-product-portal/blob/main/docs/adr/0031-domain-roles.md).
- **[UI]**: Admins can deactivate and reactivate users from the People page. A **Deactivated** tag marks these users wherever they appear. User pickers, notifications and emails skip them.
- **[UI]**: The People page now assigns global roles to groups and machine users alongside users. Different columns can be sorted together.
- **[UI]**: Data Product teams can now include groups and machine users alongside users. The Add team member modal provides a searchable identity table with type filtering and a role selector. The Owner option is available only for users.
- **[Marketplace]**: The marketplace lists Data Products instead of Output Ports. Search matches on a Data Product's name, description, about, Output Ports and the Technical Assets those Output Ports expose. When a Data Product has a single Output Port with at most one access mode, **Add to cart** adds it directly; otherwise a dialog lets you pick the Output Ports and an access mode for each.
- **[API/UI]**: Admins choose the default access mode per Technical Asset type in the access mode settings, where Technical Asset types are now picked in a table with an included and a default checkbox. Types an access mode can't drop, because they are in use or it is their default, are locked with an explanation instead of failing on save, and so is removing an access mode that is in use or still a default. `GET /api/v2/configuration/access_modes` returns `default_for_technical_asset_types` and `in_use_technical_asset_types` for each access mode.
- **[Plugins/UI]**: Plugins can set `UIElementString.placeholder` to show placeholder text in string inputs.
- **[API/UI/Plugins]**: Plugins can set `PlatformMetadata.namespace_max_length` to control Technical Asset namespace suggestions and validation, including API creation. The default remains `NAMESPACE_MAX_LENGTH` (64 unless configured otherwise). Existing namespaces are unchanged.
- **[API/UI]**: Technical Asset namespaces now need to be unique only within the same asset type and Data Product. Different asset types in a Data Product can share a namespace.
- **[Plugins]**: Core provides `get_azure_plugin_url`, shared with Azure Blob, so custom Azure plugins can use the same parent-platform link.
- **[Auth]**: `OIDC_IDENTITY_SOURCE=access_token` reads the user's name and email from the validated access token instead of the userinfo endpoint, so providers such as Microsoft Entra ID can log in. `OIDC_USER_ID_CLAIM` and `OIDC_EMAIL_CLAIM` choose the claims to use. The default stays `userinfo`, so existing setups need no change. See [Authentication](./developer-guide/authentication.md#setting-up-oidc).
- **[Deployment]**: `POSTGRES_AUTH_MODE=azure` logs in to Azure Database for PostgreSQL with a short-lived Microsoft Entra ID token instead of a password, for every database connection the backend opens. The default stays `password`, so existing setups need no change. Other token sources can write a password file for `PGPASSFILE`. See [Installation](./developer-guide/installation.md#database).

### bugfixes

- **[Auth]**: The backend fetches the identity provider's signing keys again when a token uses an unknown key, so a key rotation no longer rejects every sign-in until a restart.
- **[Auth]**: The CLI's device login refuses to approve, deny or complete a device code that is expired, denied or already used, and answers 404 for an unknown one instead of 500. The backend no longer writes the identity provider's tokens to its debug log.
- **[Auth]**: With the default `OIDC_IDENTITY_SOURCE=userinfo`, a first sign-in only links to an existing user with the same email when userinfo reports that email as verified (`email_verified` true). Before, an unverified email was enough to take over that user. With `userinfo`, a signed-in user's portal email also only follows an email change at the identity provider once that email is verified. Emails are matched regardless of case, and two parallel first sign-ins no longer fail with a 500 or create two users whose emails differ only in case. Creating users, one by one or in a batch, also refuses an email that an existing user has in another case. See [Authentication](./developer-guide/authentication.md#linking-to-an-existing-user).
- **[UI]**: When creating a Technical Asset fails, the form shows the backend's reason, such as a plugin validation message, instead of only "Failed to create Technical Asset".
- **[API]**: The backend turns off PostgreSQL JIT compilation for its own connections. With about 1,000 Data Products, compiling took over a second per marketplace search and Output Port list, for queries that run in milliseconds.
- **[API]**: Deleting a Technical Asset, directly or through its Data Product, also deletes its plugin configuration.
- **[UI]**: Switching platforms during Technical Asset creation clears the previous service and preview. Switching types refreshes automatic namespace suggestions and revalidates manually entered namespaces without replacing them.
- **[UI]**: The namespace check when creating a Technical Asset no longer reports a namespace as taken because an Output Port uses it. It now checks the Technical Assets of the Data Product, like saving does.
- **[API]**: Configuration managers who are not admins can no longer delete a Data Product type that only Hidden Data Products use, and migrating a Data Product type now also moves the Hidden Data Products they can't see.
- **[API]**: Deleting a Data Product lifecycle no longer deletes the Data Products and Output Ports that use it. They keep existing without a lifecycle.
- **[API]**: Deleting a tag, or updating or deleting a Data Product type or lifecycle, that doesn't exist returns a 404 instead of a 500.
- **[API/UI]**: Users whose only role is on an Output Port of a Hidden Data Product can approve and deny its Technical Asset link requests again, and their pending actions no longer fail.
- **[API/UI]**: Revoking an Input Port ends every active grant, also when a renewal overlaps the grant it replaces. Before, the consumer kept access through the older grant.
- **[API/UI]**: Request, decision and revocation times are stored in UTC, also when the backend or database server is not in UTC. They used to be stored in the server's local time on such setups. Existing rows are not converted, so on those setups times recorded before the upgrade can show up to a few hours off.
- **[Auth]**: When loading the current user, a missing, invalid or expired access token returns a 401 instead of a 500, and the reason is logged. A userinfo endpoint that rejects the token or returns no valid email returns a 401, and an unreachable or failing one returns a 503, both instead of a 500.

## 0.8.1

### breaking changes

- **[Helm]**: The blue and green themes and the `theme_configuration` value were removed. The portal always uses the Dataminded theme.
- **[API/UI]**: Domain environments are no longer supported. Environments are now declared on each Data Product; the upgrade transfers existing Domain selections to their Data Products, using global defaults when a Domain had no selection. Environments already declared on Data Products are unchanged, and their selections cannot be removed.
- **[API]**: The query statistics `PATCH` and `DELETE` endpoints only accept `date` as a `YYYY-MM-DD` string and `query_count` as a JSON integer between 0 and 2147483647. Other values, including timestamps, datetimes, booleans and numeric strings, are rejected with a 422; malformed dates used to return a 400. The query statistics `GET` endpoint rejects a `day_range` above 3650 with a 422.
- **[API]**: Creating a Domain requires a `namespace`. It must be unique among Domains and cannot be changed afterwards. Existing Domains get a namespace derived from their name; a numeric suffix is added when two names collide, and a Domain whose name has no usable characters gets its id as namespace.
- **[API]**: Deleting a Domain that has finalizers returns `202` and marks it as `deleting` until every finalizer is removed. A `deleting` Domain cannot be updated or assigned to Data Products or Explorations; the database enforces the assignment rule too. If a write made directly in the database still leaves the Domain in use when its last finalizer is removed, the deletion is cancelled and the Domain is active again.
- **[API]**: Namespaces made only of dots (`.`, `..`) are rejected for every resource, so they can never resolve to a parent path when used to name infrastructure. Existing namespaces are not changed.
- **[API/UI]**: Adding an Output Port is now a Data Product permission instead of a global one, so only users and groups with a role on that Data Product can add Output Ports to it. The upgrade removes the global permission from every role and grants the new one to every Data Product role that can add Technical Assets, such as Owner.
- **[SDK]**: `update_environment_is_global` is renamed to `update_environment`, and its body `EnvironmentUpdateGlobal` to `EnvironmentUpdate`, in the Python SDK and the CLI's `pkg/api`. The same `PATCH /api/v2/configuration/environments/{id}` now also sets the Environment `position`, and only changes the fields you send. `SelectOption.value` can now also be an integer, so its type in the SDK and the CLI widens to include one.
- **[SDK]**: `AbstractEventHandler` has a new abstract method `on_domain_event`. Handlers that subclass it directly, instead of `ReconcileEventHandler`, must implement it.
- **[SDK]**: `OutputPortQueryStatsUpdate.date` and `OutputPortQueryStatsDelete.date` are now `datetime.date` instead of `str` in the Python SDK, and `time.Time` instead of `string` in the CLI's `pkg/api`. Pass a `datetime.date`, not a `datetime.datetime`: the SDK sends the time part along and the request is rejected.

### features

- **[UI]**: Data Product creation events in PostHog now include visibility, allowing Hidden Data Product adoption to be measured for both Product Studio and cart checkout.
- **[Provisioner]**: Domains can be provisioned. The portal sends a `domain.event` webhook when a Domain is created, updated or deleted, Domains support finalizers (`POST /api/v2/configuration/domains/{id}/finalizers` and `DELETE /api/v2/configuration/domains/{id}/finalizers/{finalizer}`), and the SDK has a `ResourceType.DOMAIN` reconciler.
- **[API]**: Every response that embeds a Domain, such as Data Products, Explorations and Output Ports, now includes its `namespace`.
- **[Plugins]**: Templates and `validate_configuration` can use the Domain's namespace, e.g. `{domain.namespace}`.
- **[UI]**: Empty lists and tables now say why they are empty in a consistent way.
- **[API/UI]**: Producing teams can post [Announcements](./concepts/output-ports/announcements.md) on an Output Port. Members of its Consuming Data Products and owners of its consuming Explorations are notified, and the top of the Home page shows their pending requests and Announcements.
- **[API/UI/Plugins]**: Technical Assets can have settings per Environment, such as a smaller database in `dev` than in `prd`. Plugins declare them as typed fields with a default, defaults per Environment and options that are disabled per Environment. Teams choose them in a matrix when they create a Technical Asset and edit them later in its Settings tab. The values are in `environment_values` on `GET` and `POST /technical_assets`, and `PUT /technical_assets/{id}/environment_configuration` saves them, with errors per Environment and field. `POST /technical_assets/{id}/environment_configuration/validate` and `POST /technical_assets/environment_configuration/validate` (for a Technical Asset that doesn't exist yet) run the same checks without saving, and the UI calls them right after each change. The PostgreSQL plugin has engine version, size, storage and instance name per Environment; its migration fills them for existing Technical Assets.
- **[UI]**: Creating a Technical Asset opens a full page instead of a popup.
- **[UI]**: Admins can set the order of Environments in Settings → Environments. The portal shows Environments in that order everywhere, for example `dev` before `prd`.

### bugfixes

- **[SDK]**: `ReconcileEventHandler` now returns `{"status": "queued"}` or `{"status": "ignored", ...}` for every event. Webhook endpoints typed to return a dict, like the example provisioner's, no longer answer 500, which made the portal log every webhook as failed.
- **[General]**: Creating a Data Product, Exploration or Domain whose name has no letters or digits (for example `!!!`) no longer fails with a generic error. Data Products and Domains ask for a namespace instead, and Explorations show a validation error on the name.
- **[API]**: A query statistics `PATCH` that contains the same day and consumer more than once no longer fails with a 500; the last entry is used.
- **[API]**: Authorization checks the id the endpoint acts on. Before, a user with rights on one Data Product could act on another by passing the first id in the query string, for example to delete it or to add Role Assignments to it. An id with the same name elsewhere in the request is now ignored, and an id that cannot be read is denied with a 403.
- **[UI]**: Output Port tables now show the same quality status as the Output Port detail page.
- **[UI]**: The browser tab shows the portal name set in Settings → Theme, like the sidebar, instead of always "Data Product Portal".
- **[MCP]**: Search, Data Product analytics and the marketplace overview no longer fail when a Hidden Data Product owns Technical Assets. Technical Assets of Hidden Data Products are now left out for users who can't see the Data Product, also in the Technical Asset details and Glue tools.
- **[API]**: Configuration managers who are not admins can delete a tag that is used by a Hidden Data Product, a private Output Port or a Technical Asset they can't see. Before, the deletion failed.
- **[API/UI]**: The Output Port graph no longer fails for consumers of an Output Port of a Hidden Data Product. They see its linked Technical Assets, as on the Output Port details, but not the Hidden Data Product itself.

## 0.8.0

### breaking changes

- **[API]**: A technical asset's `configuration` is now published as a generic object rather than a typed union, so the schema is identical regardless of which plugins are installed. Regenerated SDK, CLI and frontend clients will see the type change, and `AccessGranularity` no longer appears in generated code.
- **[API]**: A technical asset's `configuration` object identifies its plugin type with `name` instead of `configuration_type`. Existing clients sending or reading `configuration_type` need to switch to `name`.
- **[API]**: Output Port create and update requests take `access_type_id` instead of `access_type`. Responses now return `access_type` as an object (`id`, `name`, `access_function`) instead of the former enum string. Look up Access Type ids with `GET /api/v2/configuration/output_port_access_types`.
- **[SDK]**: Typed technical asset configurations such as `PostgreSQLTechnicalAssetConfiguration`, and `AccessGranularity`, moved from `sdk.api_client.models` to `sdk.plugins`. Provisioners need to update their imports.
- **[API]**: `POST /api/v2/plugins/render_technical_asset_access_path` now requires `data_product_id`, `namespace` and `technical_mapping`, and the caller needs permission to create technical assets on that data product.
- **[Database]**: Installations older than 0.7.3 must upgrade to 0.7.3 before upgrading further. The migrations that moved the Snowflake, Databricks, S3, Glue, Redshift and PostgreSQL technical asset tables out of core had their old data-migration logic removed.

### features

- **[General]**: Added support for Hidden Data Products, they are only visible to people with direct access to them.
  This allows you to use Data Product Portal to also manage sensitive data products that should not be visible to everyone in the organization.
- **[General]**: Added Output Port Access Types. Admins define their own Access Types in Settings and map each one to an Access Function (Auto-approve, Approval required or Invite only). Existing Output Ports are migrated to the preconfigured Unrestricted, Restricted and Private Access Types.
- **[API]**: Added CRUD operations for new identities Groups and Machine Users alongside group membership management endpoints. Every identity now offers also batch endpoints.
- **[Plugins]**: Plugins can mark their technical asset type as not shareable with `shareable=False` in their platform metadata. Technical assets of that type can't be linked to an Output Port, and producers see this in the UI.
- **[Plugins]**: Plugins get the technical asset, its data product and their domain. `validate_configuration` receives them as `context`, and `render_template` as `plugin_context`, so result string and technical info templates can use `{technical_asset.namespace}`, `{data_product.namespace}` and `{domain.name}`.
- **[Plugins]**: New AWS Parameter Store plugin (`ParameterStoreTechnicalAssetConfiguration`) for secrets. Its technical assets are not shareable. Parameters are named `/<environment>/<data product namespace>/<parameter name>`, and names AWS doesn't accept are refused.

### bugfixes

- **[User Deletion]**: A bug caused user deletion to fail if the user was involved in an audit event.
- **[Helm]**: Fix translation override file path
- **[Database]**: `python -m app.db_tool migrate` now stops when technical assets exist whose plugin is not installed, instead of the portal failing every request that loads them. Reinstall the plugin, or delete those technical assets.
- **[Auth]**: Users' first name is now taken from the OIDC `given_name` claim instead of `name`, which showed the last name twice (for example "Jane Doe Doe"). If the provider sends no `given_name`, `name` is used as before. Existing users are corrected on their next login.
- **[Auth]**: A `DEFAULT_USERNAME` without a dot before the `@` no longer fails when OIDC is disabled.
- **[General]**: Fix translation file by adding more nested translations for Data Products, Output ports and Technical assets.
- **[General]**: Output Port owners can renew access for consumers, following the same rules as the consumer-side renew (revoked, expired, denied, cancelled, expiring soon or declined renewal), while keeping the access history. Icons were removed from the access action buttons.


## 0.7.4

### bugfixes

- **[MCP]**: Fix MCP tool calls

## 0.7.3

### bugfixes

- **[Device Flow]**: Issue in device flow caused failure during login

## 0.7.2

### bugfixes

- **[Explorations]**: Fixed a bug where requesting an output port as an exploration input port could fail with a 500 error due to a misconfigured access duration.
- **[Explorer]**: Fixed a bug where explorer returned empty results if hidden products were returned.

## 0.7.1

### breaking changes

- **[API]**: Access durations configuration switched URL path from /v2/access_durations to /v2/configuration/access_durations. Please update your API calls accordingly.
- **[API]**: Remove deprecated `/v2/data_products/{id}/link_input_ports`
- **[API]**: Modified the body of the following routes to enable selection of access modes:
  - Create data product: `/v2/data_products`
  - Request input ports for data product: `/v2/data_products/{id}/input_ports`
  - Create exploration: `/v2/explorations`
  - Request input ports for exploration: `/v2/explorations/{id}/input_ports`
- **[API]**: Changed the way to filter data product and output ports to only show those the current user is assigned to. The new filter is called `assignmentFilter` and can be set to either `only_assigned` or `all`. This makes both consistent
- **[Webhook v1]**: Removed webhook v1 support, use the [provisioner SDK](./developer-guide/provisioner.md) to handle webhook events instead.

### features

- **[General]**: Added support for access modes on Technical Assets, Output Ports and Input Ports
- **[General]**: Made improvements to application shut down, shut down now wait for all backgrounds tacks to finish and ensure all v2 webhook events are sent before the application is shut down.
- **[General]**: Performance improvements for all output port endpoints, since we now cache the Embedding models used in output port search
- **[General]**: We now allow changing DB pool settings, this allows you to tweak this for your specific environment. We set the default to a pool of 20 and a max overflow of 20, which should be sufficient for most installations.
- **[Data model]**: Allow uploading the data model of an output port through the UI
- **[Data Product Roles]**: Data product roles can now also give rights to all output ports under a data product, instead of only the data product itself. By default a Data Product owner, can do all actions on all Output Ports under that Data Product.
- **[General]**: Introduced settings that allow domains to specify their own set of enabled environments or use the global default.

### bugfixes

- **[Provisioner]**: Access to the finalizer endpoint of exploration and data product is now only possible as an admin. The provisioner should always run with admin credentials.

## 0.7.0

### breaking changes

- **[Infrastructure Lambda]**: With the introduction of the new provisioner and reconciler the infrastructure lambda is no longer supported. The `INFRASTRUCTURE_LAMBDA_ARN` setting is no longer used and no lambda will be triggered on certain calls.

### features

- **[Input port]**: Input ports now contain a decision note, which can be used by the reviewer of an access request to show why they denied or approved access
- **[Product studio]**: A My Requests page has been added to Product Studio, which shows all access requests you have made and their status. This allows you to track your access requests in one place.
- **[General]**: [Timebound access](./concepts/input-ports.md) has been added to the product studio for both data products and explorations.

### bugfixes

- **[Temporary Admin]**: Fixed a bug where temporary admin rights were expired directly after it was set due to timezone differences in the backend.

## 0.6.1

### features

- **[MCP]**: Extended the MCP server with tools to fetch AWS credentials and use those credentials to query Glue and Athena. This allows the MCP server to fully execute "Talk to your data" requests if configured correctly.
- **[SDK]**: Added support for [Infra provisioners](./developer-guide/provisioner) to the SDK. This allows for a robust way to provision infra based on changes in Portal.
- **[UI]**: Allow deletion of an Exploration you own

## 0.6.0

### breaking changes **[API]**:
- All v1 endpoints have been removed. Migrate to API v2 if not yet done so.
- The API v2 for getting a data product does not return the data product settings anymore, there is a seperate endpoint for that.
- Because of the removal of the v1 endpoints, the callback endpoint of the device flow has also changed.
  Please migrate your OIDC provider to allow for the endpoint `<HOST>/api/v2/authn/device/callback` instead of the previous `<HOST>/api/auth/device/callback/` **The trailing slash is removed, this is important depending on the provider you use**
- The get data products endpoint (GET /api/v2/data_products) now returns `input_port_count` instead of `output_port_count`, the variable `output_port_count` was incorrectly named
- The input ports endpoint for data products (`GET /api/v2/data_products/{id}/input_ports`) now does not return the data_product anymore, the data product was the same one you where already querying via the id path parameter.
- The Get Input Ports For Output Port (`GET /api/v2/data_products/{data_product_id}/output_ports/{output_port_id}/input_ports`) now does not return the output port anymore in every of the input ports, as that is the one from the path parameter `output_port_id`. It also returns `consuming_abstract_data_product` instead in preparation of adding explorations to input ports
- The Get User Pending Actions endpoint (GET /api/v2/users/current/pending_actions) now returns for input ports the consuming_abstract_data_product instead of the data_product. Also the pending action type `DataProductOutputPort` is renamed to `InputPort` In preparation of adding explorations to input ports.
- The output port links in technical assets endpoints now returns the output port under `output_port` instead of `output`
- MCP: The MCP authentication has been improved to work with more applications, however for this to work the callback  `<HOST>/mcp/auth/callback` needs to be added to the callback url of the OIDC provider.

### features

- **[SDK]**: We ship a full python client SDK which mirrors the openapi spec for easier integration.
- **[Explorer]**: Domain container nodes are now visible in the global graph explorer, grouping data products by domain with distinct colours
- **[Postgresql]**: Postgresql plugin defining technical assets
- **[Docs]**: Adding an architecture overview
- **[UI]**: Remove audit logs page
- **[Output ports]**: Rename the `access_type` value `public` to `unrestricted` for output ports.
- **[Events]**: v2 implementation of the webhook events, making it easier to react to changes in Portal.
Events are automatically emitted on database creation, update and deletion events. Currently only applied on Exploration entities.
- **[General]**: Migrated portal to run in a single container, making deployment easier.
- **[UI]**: Show schema information on an output port. It is defined using the Bitol [ODCS specification](https://bitol-io.github.io/open-data-contract-standard/v3.1.0/). For more details look [here](./developer-guide/schema-information.md).
- **[Posthog]**: Track output port consumption — daily metric reporting total approved input ports, split by consumer type (data product vs exploration).

### bugfixes

- **[Output ports]**: In output port card, the remove button to unlink an asset from an output port was not grayed out when missing permissions.
- **[Output ports]**: Deleting output ports with a quality summary caused errors.
- **[Output ports]**: Linking and unlinking technical assets to output ports was denied.
- **[Technical Asset Creation]**: Broken technical asset creation flow is fixed.
- **[Add user to Data Product]**: Bad authorization resolves caused issues with this specific action.
- **[Output ports]**: Technical asset tab missed icons
- **[Technical Asset]**: Radio button is selected but not captured causing validation issues
- **[Explorer]**: Fixed reversed arrow direction in the "Data Products" only view. Arrows now point from Producer to Consumer, consistent with the "All" view. Also fixed broken animations in the global explorer view.
- **[Data Product]**: Fixed an issue where updating a setting would not invalidate the correct cache, resulting in a broken state
- **[General]**: Improved the performance of several endpoints by ensuring we load less data.

## 0.5.1

### features

- **[Explorer]**: Improved the explorer loading times, on our sample data the call went from 10s to 50ms, a 95% reduction

### bugfixes

- **[Product Studio]**: Missing counts for "produces" and "consumes" columns
- **[Marketplace]**: The existence of *private* output ports caused server errors for non-owning users.
- **[Posthog]**: Platform access tiles were not tracked if environments were not present.

## 0.5.0

This migration can take some time, depending on the amount of output ports present, as embeddings are calculated for every output port.

### features
- **[API Migration]**: Added the [API v2 migration](./technical-reference/api-v2.md) to the docs. The old API is now deprecated and in the 0.6.0 the old API will be removed.
- **[Data quality]**: Support ingesting data quality summary data and showing the overall status on output ports.
  For more details look at the [data quality documentation](./developer-guide/data-quality-information.md)
- **[Technical Mapping]**: Reworked source aligned concepts to [technical mapping ](./concepts/technical-assets.md#%EF%B8%8F-technical-mapping)
- **[Search]**: Improved search functionality in the marketplace, the search now understands the context of the search term.
- **[Product Studio]**: The product studio is the new location to manage your data products and output ports. You can view and edit all your data assets in one convenient location.
- **[Technical Asset Configuration]**: We have migrated away from a single table for configurations. Each plugin type now has it's own table. Make sure to write a migration script for your own technologies as well.
- **[Technical Integration Plugins]**: Technical integrations are now provided from the backend, including the behavior of the access tiles and form generation. They can be enabled or disabled via environment variables.
- **[Docs]**: Added a FAQ section to the docs about Data Product thinking.

### bugfixes

- **[Marketplace]**: Fixed an issue where long domains could result in inconsistent sizing of the cards
- **[Team]**: Fixed an issue where added members did not get the correct rights assigned.

### deprecations

- **[API]**: Full v1 version of the API is deprecated and will be removed in 0.6.0

## 0.4.2

### features
- **[Usage]**: Added usage tabs with curated queries and query statistics on data products. This feature is still in Beta.

- **[Explorer]**: Removed technical assets from full explorer view for clarity. Improved performance of graph fetching.

- **[Admin rights]**: It is no longer allowed to have permanent admin rights. Users who were admins before will now get the option to temporarily elevate themselves to super user rights.
This avoids the pitfall where you permanently are allowed to do everything and no longer have a view on how the normal user flow looks.

- **[API]**: We are working on a v2 version of the API, we have already migrated the endpoints:
  - `/api/data_product_lifecycles` -> `/api/v2/configuration/data_product_lifecycles`
  - `/api/data_product_settings` -> `/api/v2/configuration/data_product_settings`
  - `/api/data_product_types` -> `/api/v2/configuration/data_product_types`
  - `/api/domains` -> `/api/v2/configuration/domains`
  - `/api/environments` -> `/api/v2/configuration/environments`
  - `/api/platforms` -> `/api/v2/configuration/platforms`
  - `/api/tags` -> `/api/v2/configuration/tags`
  - `/api/theme_settings` -> `/api/v2/configuration/theme_settings`
  - `/api/authz` -> `/api/v2/authz`
  - `/api/role_assignments/dataset` -> `/api/v2/authz/role_assignments/output_port`
  - `/api/role_assignments/data_product` -> `/api/v2/authz/role_assignments/data_product`
  - `/api/role_assignments/global` -> `/api/v2/authz/role_assignments/global`
  - `/api/roles` -> `/api/v2/authz/roles`

### bugfixes
- **[Explorer]**: Removed dangling pointers when disabling certain types. Show datasets in view if they don't have technical assets added yet.

## 0.4.1

### features
- **[Shopping experience]**: We have added a new shopping experience, which allows you to add output ports to your cart,
  and request access to multiple output ports at once. We also added the required field, business justification to the
  access requests. This will help the reviewer of your access request understand why access is needed.
- **[Product Tour]**: Shows a small tutorial upon creation of your first data product.
- **[Marketplace search]**: Support searching for data outputs using name and description as well as its technical assets.

### bugfixes
- **[MCP]**: Fixed OAuth issues with MCP server.

### deprecations
- **[API]**: Deprecated `POST /api/data_products/{id}/dataset/{dataset_id}` endpoint, use `/api/data_products/{id}/link_datasets` instead.

## 0.4.0

- Rename data outputs to technical assets
- Rename datasets to output ports

### features

- **[Output Ports]**: Breaking change: Output ports are now tightly coupled to exactly one Data Product.
- **[Technical Assets]**: Added drag and drop flow.
- **[Marketplace]**: Reworked marketplace UX.

### bugfixes

- **[UX]**: Various UX bugs, pagination, ...

## 0.3.7

### features

- **[Products]**: Added filtering on roles.
- **[Docs]**: Proper URL.

### bugfixes

- **[History]**: Deletes caused not found errors in frontend.
- **[Backend]**: Fix detached instance errors, also fixes mails.

## 0.3.6

### features

- **[Explorer]**: Introduce domain nodes and new layout algorithm
- **[Backend]**: Performance optimization for queries.
- **[Helm]**: Add default MCP paths to ingress default values
- **[MCP]**: Extend tools with roles functionality, more visibility for experiment, rollback OAuth lib update

### bugfixes

- **[Posthog]**: Correct disabling of analytics
