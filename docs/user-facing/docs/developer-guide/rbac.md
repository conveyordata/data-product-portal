---
sidebar_position: 4
title: Role-Based Access Control
description: Understanding and configuring RBAC in the Data Product Portal
---

# Role-Based Access Control (RBAC)

The Data Product Portal uses a flexible Role-Based Access Control (RBAC) system to manage permissions across the platform. This system allows fine-grained control over who can perform specific actions at different levels of the organization.

## Core Concepts

The RBAC system is built on four key concepts: **Scopes**, **Actions**, **Roles**, and **Assignments**.

### Scopes

Scopes define the context or level at which permissions are applied. The portal supports four scopes:

- **Global**: Platform-wide permissions that apply across the entire portal (e.g., managing users, groups and platform configuration)
- **Data Product**: Permissions specific to a single data product (e.g., updating properties, managing team members)
- **Output Port**: Permissions for individual output ports (e.g., approving access requests, managing links)
- **Domain**: Permissions on a single domain (e.g., creating data products in it, managing its role assignments). Domain roles and their assignments are managed through the API until the portal offers them.

### Actions
Actions represent specific operations that can be performed in the portal. Each action is tied to both API endpoints and UI features. Your ability to perform an action depends on the roles assigned to you in the relevant scope.

Examples of actions include:

**Global Actions:**
- `GLOBAL__UPDATE_CONFIGURATION` - Modify platform configuration
- `GLOBAL__CREATE_USER` - Add users to the platform
- `GLOBAL__CREATE_GROUP` - Add groups to the platform
- `GLOBAL__CREATE_MACHINE_USER` - Add machine users to the platform

**Domain Actions:**
- `DOMAIN__CREATE_DATA_PRODUCT` - Create a Data Product in the domain, or move one into it
- `DOMAIN__CREATE_EXPLORATION` - Create an Exploration in the domain

A global role that holds a domain action, such as Everyone, allows it in every domain.

**Data Product Actions:**
- `DATA_PRODUCT__CREATE_OUTPUT_PORT` - Add output ports to the data product
- `DATA_PRODUCT__MANAGE_MACHINE_USERS` - Create, rotate, revoke and delete scoped machine users of the data product
- `DATA_PRODUCT__UPDATE_PROPERTIES` - Modify data product metadata
- `DATA_PRODUCT__UPDATE_SETTINGS` - Change data product settings
- `DATA_PRODUCT__CREATE_USER` - Add team members
- `DATA_PRODUCT__APPROVE_USER_REQUEST` - Accept membership requests
- `DATA_PRODUCT__CREATE_TECHNICAL_ASSET` - Add technical assets

**Output port Actions:**
- `OUTPUT_PORT__UPDATE_PROPERTIES` - Modify output port metadata
- `OUTPUT_PORT__APPROVE_USER_REQUEST` - Accept access requests
- `OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST` - Approve data product links
- `OUTPUT_PORT__REVOKE_DATAPRODUCT_ACCESS` - Remove data product access

:::note
Actions are defined in the backend codebase and can be extended by the development team.
If you need additional actions for your use case, feel free to submit a pull request.
:::

### Roles

Roles are collections of actions grouped together for a specific purpose. The portal supports both predefined and custom roles.

**Predefined Roles (Prototypes):**
- **Owner**: Full control over resources within their scope
- **Everyone**: Default permissions available to all users
- **Custom**: Roles created specifically for your organization's needs

Roles can be created and customized for each scope. When creating a custom role:
1. Choose the scope (Global, Data Product or Output Port; Domain roles are created through the API for now)
2. Assign a descriptive name
3. Select the actions this role should be allowed to perform

### Role Assignments

Role assignments link identities to roles within a specific scope. Global and Data Product roles support users, groups and machine users:
- **Global roles** are assigned through the People page and apply platform-wide
- **Data Product roles** are assigned when adding team members to a data product
- **Output Port roles** are assigned when granting access to output ports
- Identities can have different roles in different scopes simultaneously
- Each identity can have only **one global role** at a time

#### Group Role Assignments

Groups can receive global and resource-specific role assignments.
Users and machine users that belong to a group inherit the group's access.
Removing a member revokes the access inherited through that group.
Groups cannot contain other groups.

## Accessing RBAC Settings

### Gaining Admin Rights

To access and configure RBAC settings, you need temporary admin privileges:

1. **Verify Admin Eligibility**: Your global role, or the role of one of your groups, must carry the **Become admin** permission
   - The **Platform admins** group holds the **Admin** role, which carries it
   - Ask an admin to add you to that group or to give you such a role. The portal has no screen for group members: an admin adds you through the API (`POST /api/v2/groups/{id}/members`) or the SDK's `add_group_members`, or assigns you **Admin** on the People page, which replaces your current global role

2. **Activate Temporary Admin Privileges**:
   - Click your user menu in the top-right corner of the portal
   - Select **"Gain temporary admin privileges"**
   - Admin privileges are granted for 10 minutes
   - An admin badge will appear while active

3. **Access RBAC Settings**:
   - Once admin privileges are active, a **Settings** option appears in the navigation
   - Navigate to **Settings** → **Roles**
   - Here you can view and manage roles for all scopes

4. **Revoke Admin Privileges**:
   - Click your user menu
   - Select **"Remove admin privileges"**
   - Admin privileges automatically expire after 10 minutes if not manually revoked

:::important
Temporary admin privileges provide full access across the platform.
All actions performed while in admin mode are still audited under your user account.
Use admin privileges judiciously and revoke them when finished.
:::

Only users can become admin. A group holding **Become admin** passes it on to its users, but never becomes admin itself, and machine users never do.

### Who May Become Admin

Only an admin can change who may become admin. Anyone else gets a 403 when they:
- give **Become admin** to a role, or change or delete a role that carries it
- assign, change, approve or remove a global role assignment of such a role
- add, replace or remove members of a group that holds such a role, or delete that group

The roles table and the People page show these roles as read-only unless you are admin.

### Recovering Admin Access

If nobody who may become admin can still log in, there are two ways back:
- Call the API with the `PORTAL_API_KEY`. That logs in as the system account, which is always admin, so it can assign a role carrying **Become admin**.
- Run the recovery command from a shell in the backend container, where the backend's configuration and database access are available:

  ```bash
  python -m app.db_tool recover-admin <email>
  ```

  It makes the user with that email admin for one hour, without checking whether they may become admin. It refuses an unknown email, and every use is logged and recorded as an event on the user. It changes no role, assignment or group: as admin, the user then repairs who may become admin (see [Gaining Admin Rights](#gaining-admin-rights)).

You can see what the RBAC settings page looks like below:
![An overview of the RBAC settings for the Data Product scope](./img/rbac.png)

## Managing Roles

### Creating Custom Roles

1. Navigate to **Settings** → **Roles** (This requires admin privileges)
2. Select the scope for which you want to create a role
3. Click **"Create Role"**
4. Provide:
   - **Role Name**: A descriptive name for the role
   - **Description**: A longer description that explains the context for the role
5. Click **Create**
6. Assign actions:
   - **Actions**: Select all actions this role should be permitted to perform by ticking the checkboxes

### Modifying Existing Roles

1. Navigate to **Settings** → **Roles**
2. Find the role you want to modify
3. Update the name (via modify) or adjust the permitted actions. Action changes are saved automatically
4. Save your changes

:::caution
Modifying a role affects all identities currently assigned that role. Changes take effect immediately.
:::

## Assigning Roles to Identities

### Global Role Assignment

Global roles for users, groups and machine users are assigned by administrators through the People page:

1. Navigate to **People** (requires admin privileges)
2. Find the identity you want to assign a role to
3. Select the desired role from the dropdown in the **Global Role** column
4. The assignment takes effect immediately

A role that carries **Become admin** can only be assigned or removed by an admin, see [Who May Become Admin](#who-may-become-admin).

### Deactivating Users

Users are deactivated, not deleted, so the history of who requested, decided and owned what stays readable ([ADR-0029](https://github.com/conveyordata/data-product-portal/blob/main/docs/adr/0029-deactivate-and-anonymise-identities.md)).

1. Navigate to **People**
2. Click **Deactivate** on the user's row and confirm

A deactivated user keeps showing up in teams, requests, history and notifications, with a **Deactivated** tag next to their name. A deactivated user:
- can no longer sign in or use an existing token, also when they come back with a new identity provider subject but the same email. They see a message to contact a Portal admin.
- keeps their role assignments, requests and ownership. Their pending requests stay open for the approver to decide.
- can't be added to a team, made an owner or given a global role, and doesn't receive notifications or emails.

Click **Reactivate** on the row to give the user back exactly the access they had. Deactivating needs `GLOBAL__DELETE_USER` and reactivating needs `GLOBAL__CREATE_USER`. You can't deactivate yourself or the system account. Deactivating everyone who may become admin locks admin access out; see [Recovering admin access](#recovering-admin-access).

Through the API, `DELETE /api/v2/users/{id}` and `DELETE /api/v2/users/batch` deactivate users, `POST /api/v2/users/{id}/reactivate` reactivates one, and `GET /api/v2/users` leaves deactivated users out unless `include_deactivated=true`. Groups and machine users are still deleted.

### Data Product Role Assignment

Data product team members are assigned roles when added to the product:

1. Navigate to the data product's detail page
2. Go to the **Team** tab
3. Click **"Add Team Member"**
4. Assign an identity (user, group or machine user) a role (e.g., Owner, Viewer, Custom Role)
5. Users can also **request to join** a data product, specifying their desired role
6. Existing team members with appropriate permissions can approve these requests

**Only users can be assigned the Data Product Owner role**

### Output Port Role Assignment

Output port access is managed separately from data product membership:

1. Navigate to the output port detail page
2. Manage access through the **Access** tab
3. Grant permissions based on configured roles
4. Access can be requested by data product owners and approved by output port owners

## Use Cases

### Platform Administrator

A platform administrator needs to configure the entire portal:

1. Ensure they are in the **Platform admins** group, or hold another role that carries **Become admin**
2. Gain temporary admin privileges through the user menu
3. Access **Settings** to configure platform-wide options
4. Manage global roles through the **People** page
5. Revoke admin privileges when finished

### Data Product Owner

As a data product owner, you have full control over your product:

1. By default, owners can:
   - Update data product properties and settings
   - Add and remove team members
   - Create and manage output ports
   - Approve access requests from other data products
2. These permissions are defined by the `OWNER` prototype role for the Data Product scope

### Custom Role Example: Data Steward

Create a Data Steward role with limited permissions:

1. Gain admin access
2. Navigate to **Settings** → **Roles**
3. Select **Data Product** scope
4. Create a new custom role named "Data Steward"
5. Assign actions:
   - `DATA_PRODUCT__UPDATE_PROPERTIES`
   - `DATA_PRODUCT__APPROVE_USER_REQUEST`
   - (Exclude deletion and settings changes)
6. Assign this role to appropriate users on relevant data products

## API Integration

The RBAC system is fully integrated with the portal's REST API. All endpoints enforce authorization checks based on the authenticated user's roles and permissions.

When making API calls:
- Include your access token in the `Authorization` header
- The backend validates your permissions for each action
- Unauthorized requests return `403 Forbidden`
- Actions performed via API are subject to the same RBAC rules as the UI

For more information on authentication, see the [Authentication Guide](./authentication.md).

## Best Practices

1. **Principle of Least Privilege**: Grant users only the permissions they need to perform their work
2. **Regular Audits**: Periodically review role assignments to ensure they remain appropriate
3. **Use Custom Roles**: Create custom roles that match your organization's specific workflows
4. **Minimize Admin Time**: Use temporary admin privileges only when needed and revoke them promptly
5. **Document Custom Roles**: Maintain documentation of any custom roles created and their intended purpose
6. **Test Permission Changes**: Before assigning new roles broadly, test them with a limited user group
