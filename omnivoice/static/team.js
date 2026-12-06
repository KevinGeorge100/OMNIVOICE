// Team access panel (OV-047): the owner manages members through /api/users.
// Depends on helpers from app.js (api, modal, field, esc, badge, table, empty, notify, refresh).
let members = [];
let auditEntries = [];

const auditLabels = {
  "user.created": "Added member",
  "user.access_changed": "Changed role or access",
  "user.password_reset": "Reset password",
  "user.deleted": "Removed member",
  "user.password_changed": "Changed own password",
  "user.password_reset_offline": "Owner password reset (offline)",
  "tenant.created": "Created enterprise",
  "line.added": "Registered phone line",
  "tool.registered": "Registered tool",
  "knowledge.faq_added": "Added FAQ",
  "knowledge.document_added": "Added document",
  "knowledge.deleted": "Removed knowledge item",
  "line.connection_viewed": "Viewed carrier connection secret",
  "call.dial_requested": "Requested outbound call",
  "call.dial_submitted": "Outbound call accepted by carrier",
  "call.dial_failed": "Outbound call failed or uncertain"
};

const memberRoles = [
  ["admin", "Admin - configures every enterprise"],
  ["operator", "Operator - views and adds leads and slots"],
  ["read-only", "Read-only - views calls, bookings, analytics"]
];

async function loadTeam() {
  members = role === "owner" ? await api("/api/users") : [];
  try {
    auditEntries = role === "owner" ? await api("/api/audit?limit=50") : [];
  } catch (error) {
    auditEntries = [];  // the member list must still load if the trail cannot
    notify(`Activity unavailable: ${error.message}`);
  }
}

function renderTeam() {
  const list = $("team-list");
  if (!list) return;
  renderAudit();
  if (role !== "owner") {
    list.innerHTML = empty("Owner access required", "Only the account owner can manage team members. Sign in with the owner account (not an API token) to use this page.");
    return;
  }
  const names = Object.fromEntries(tenants.map(t => [t.id, t.name]));
  const scope = member => member.role === "admin" || member.role === "owner"
    ? "All enterprises"
    : member.tenant_ids.map(id => esc(names[id] || "Unknown enterprise")).join(", ") || "None";
  list.innerHTML = members.length
    ? table(["Name", "Email", "Role", "Access", ""], members.map(member => `<tr>
        <td><b>${esc(member.name)}</b></td>
        <td>${esc(member.email)}</td>
        <td>${badge(member.role)}</td>
        <td>${scope(member)}</td>
        <td>${member.role === "owner" ? "" : `<button class="secondary-btn btn-sm" type="button" data-member-edit="${esc(member.id)}">Edit</button> <button class="secondary-btn btn-sm btn-danger" type="button" data-member-remove="${esc(member.id)}">Remove</button>`}</td>
      </tr>`))
    : empty("No team members yet", "Add an admin, operator or read-only member to share access.");
}

function renderAudit() {
  const list = $("audit-list");
  if (!list) return;
  const names = Object.fromEntries(tenants.map(t => [t.id, t.name]));
  list.innerHTML = auditEntries.length
    ? table(["When", "By", "Action", "Subject", "Enterprise"], auditEntries.map(entry => `<tr>
        <td>${esc(new Date(entry.at * 1000).toLocaleString())}</td>
        <td>${esc(entry.actor_label)}</td>
        <td>${esc(auditLabels[entry.action] || entry.action)}</td>
        <td>${esc(entry.target_email || entry.detail.title || entry.detail.name || entry.detail.number || entry.target_id)}</td>
        <td>${esc(names[entry.detail.tenant_id] || (entry.action === "tenant.created" ? entry.detail.name : "") || "")}</td>
      </tr>`))
    : empty("No activity yet", "Member changes will be listed here.");
}

function tenantChecklist(selected = []) {
  if (!tenants.length) return `<p class="help">Create an enterprise first to give operators and read-only members access.</p>`;
  return `<fieldset class="check-list"><legend>Enterprises (operator and read-only)</legend>${tenants.map(t =>
    `<label class="check-row"><input type="checkbox" name="tenant" value="${esc(t.id)}" ${selected.includes(t.id) ? "checked" : ""}><span>${esc(t.name)}</span></label>`
  ).join("")}</fieldset>`;
}

function roleSelect(current) {
  return `<label class="field">Role<select name="role">${memberRoles.map(([id, label]) =>
    `<option value="${id}" ${id === current ? "selected" : ""}>${esc(label)}</option>`).join("")}</select></label>`;
}

function memberPayload(form, extra = {}) {
  const chosen = form.get("role");
  const payload = { role: chosen, ...extra };
  payload.tenant_ids = chosen === "admin" ? [] : form.getAll("tenant");
  return payload;
}

function addMember() {
  if (role !== "owner") return;
  modal("Add a team member", `${field("Full name", "name", "text", "e.g. Priya Sharma")}${field("Email", "email", "email", "name@company.com")}<label class="field">Password<input name="password" type="password" minlength="12" maxlength="128" autocomplete="new-password" placeholder="At least 12 characters" required></label>${roleSelect("read-only")}${tenantChecklist()}<p class="help">Admins see every enterprise. Operators and read-only members need at least one enterprise.</p>`, async form => {
    await api("/api/users", {
      method: "POST",
      body: JSON.stringify(memberPayload(form, {
        name: String(form.get("name")).trim(),
        email: String(form.get("email")).trim(),
        password: String(form.get("password"))
      }))
    });
    await refresh();
    notify("Team member added.");
  }, "Add member");
}

function editMember(id) {
  const member = members.find(m => m.id === id);
  if (!member) return;
  modal(`Edit ${member.name}`, `${roleSelect(member.role)}${tenantChecklist(member.tenant_ids)}<label class="field">New password (optional)<input name="password" type="password" minlength="12" maxlength="128" autocomplete="new-password" placeholder="Leave blank to keep the current password"></label><p class="help">A new password signs this member out everywhere. Role and enterprise changes apply immediately.</p>`, async form => {
    const password = String(form.get("password") || "");
    await api(`/api/users/${id}`, {
      method: "PATCH",
      body: JSON.stringify(memberPayload(form, password ? { password } : {}))
    });
    await refresh();
    notify("Team member updated.");
  }, "Save changes");
}

function removeMember(id) {
  const member = members.find(m => m.id === id);
  if (!member) return;
  modal("Remove this team member?", `<p>${esc(member.name)} (${esc(member.email)}) will lose access immediately and be signed out everywhere.</p>`, async () => {
    await api(`/api/users/${id}`, { method: "DELETE" });
    await refresh();
    notify("Team member removed.");
  }, "Remove");
}

function changePassword() {
  if (token !== "__omnivoice_cookie__") return;
  modal("Change your password", `<label class="field">Current password<input name="current" type="password" maxlength="128" autocomplete="current-password" required></label><label class="field">New password<input name="next" type="password" minlength="12" maxlength="128" autocomplete="new-password" placeholder="At least 12 characters" required></label><label class="field">Confirm new password<input name="confirm" type="password" minlength="12" maxlength="128" autocomplete="new-password" required></label><p class="help">Your other sessions are signed out. This one stays signed in.</p>`, async form => {
    const next = String(form.get("next"));
    if (next !== String(form.get("confirm"))) throw new Error("The new passwords do not match.");
    await api("/api/auth/password", {
      method: "POST",
      body: JSON.stringify({ current_password: String(form.get("current")), new_password: next })
    });
    await refresh();
    notify("Password changed. Other sessions were signed out.");
  }, "Change password");
}

$("change-password-button")?.addEventListener("click", changePassword);
$("add-member")?.addEventListener("click", addMember);
document.addEventListener("click", event => {
  const target = event.target.closest("button");
  if (!target) return;
  if (target.dataset.memberEdit) editMember(target.dataset.memberEdit);
  if (target.dataset.memberRemove) removeMember(target.dataset.memberRemove);
});
