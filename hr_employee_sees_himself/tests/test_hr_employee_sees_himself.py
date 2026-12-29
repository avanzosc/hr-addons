# Copyright 2026 Oihane Crucelaegui - AvanzOSC
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
from lxml import etree

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools.safe_eval import safe_eval


@tagged("post_install", "-at_install")
class TestHrEmployeeSeesHimself(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        module = "hr_employee_sees_himself"
        cls.group_self = cls.env.ref(f"{module}.group_hr_employee_self")
        cls.group_public = cls.env.ref(f"{module}.group_hr_employee_public")
        cls.group_base_menu = cls.env.ref(f"{module}.group_show_base_menu")
        cls.action_self = cls.env.ref(f"{module}.action_hr_employee_self")
        cls.menu_self = cls.env.ref(f"{module}.menu_hr_employee_self")
        cls.menu_directory = cls.env.ref("hr.menu_hr_employee")
        cls.base_menus = (
            cls.env.ref("mail.menu_root_discuss")
            | cls.env.ref("calendar.mail_menu_calendar")
            | cls.env.ref("contacts.menu_contacts")
            | cls.env.ref("website.menu_website_configuration")
            | cls.env.ref("utm.menu_link_tracker_root")
            | cls.env.ref("hr_holidays.menu_hr_holidays_root")
            | cls.env.ref("hr_expense.menu_hr_expense_root")
            | cls.env.ref("spreadsheet_dashboard.spreadsheet_dashboard_menu_root")
        )
        cls.user_basic = new_test_user(cls.env, login="sees_himself_basic")
        cls.user_self = new_test_user(
            cls.env,
            login="sees_himself_self",
            groups=f"base.group_user,{module}.group_hr_employee_self",
        )
        cls.user_public = new_test_user(
            cls.env,
            login="sees_himself_public",
            groups=f"base.group_user,{module}.group_hr_employee_public",
        )
        cls.user_base_menu = new_test_user(
            cls.env,
            login="sees_himself_base_menu",
            groups=f"base.group_user,{module}.group_show_base_menu",
        )
        cls.employee_self, cls.employee_other, cls.employee_no_user = cls.env[
            "hr.employee"
        ].create(
            [
                {"name": "Employee Self", "user_id": cls.user_self.id},
                {"name": "Employee Other", "user_id": cls.user_basic.id},
                {"name": "Employee Without User"},
            ]
        )
        cls.employees = cls.employee_self | cls.employee_other | cls.employee_no_user

    def _visible_menus(self, user):
        return self.env["ir.ui.menu"].browse(
            self.env["ir.ui.menu"].with_user(user)._visible_menu_ids()
        )

    def test_self_user_finds_only_own_employee(self):
        employees = self.env["hr.employee"].with_user(self.user_self).search([])
        self.assertEqual(employees, self.employee_self)

    def test_self_user_reads_only_own_employee(self):
        employee = self.employee_self.with_user(self.user_self)
        employee.invalidate_recordset()
        self.assertEqual(employee.read(["name"])[0]["name"], "Employee Self")
        for other in self.employee_other | self.employee_no_user:
            with self.subTest(employee=other.name), self.assertRaises(AccessError):
                other.with_user(self.user_self).read(["name"])

    def test_self_user_has_read_only_access(self):
        employee = self.employee_self.with_user(self.user_self)
        self.assertTrue(employee.has_access("read"))
        for operation in ("write", "create", "unlink"):
            with self.subTest(operation=operation):
                self.assertFalse(employee.has_access(operation))
        with self.assertRaises(AccessError):
            employee.write({"name": "New name"})

    def test_other_groups_do_not_give_employee_access(self):
        for user in self.user_basic | self.user_public | self.user_base_menu:
            with self.subTest(user=user.login):
                self.assertFalse(
                    self.env["hr.employee"].with_user(user).has_access("read")
                )

    def test_hr_officer_is_not_restricted(self):
        officer = new_test_user(
            self.env, login="sees_himself_officer", groups="hr.group_hr_user"
        )
        employees = (
            self.env["hr.employee"]
            .with_user(officer)
            .search([("id", "in", self.employees.ids)])
        )
        self.assertEqual(employees, self.employees)

    def test_action_shows_only_own_employee(self):
        # Superuser environment, so that only the action domain filters
        domain = safe_eval(self.action_self.domain, {"uid": self.user_self.id})
        self.assertEqual(self.env["hr.employee"].search(domain), self.employee_self)

    def test_action_kanban_view(self):
        view = self.env.ref("hr_employee_sees_himself.hr_kanban_view_employee_self")
        self.assertEqual(self.action_self.view_id, view)
        result = (
            self.env["hr.employee"]
            .with_user(self.user_self)
            .get_view(view_id=view.id, view_type="kanban")
        )
        card = etree.fromstring(result["arch"]).xpath("//t[@t-name='card']")[0]
        self.assertIn("my_dashboard_card", card.get("class").split())

    def test_my_employee_menu_visibility(self):
        self.assertEqual(self.menu_self.groups_id, self.group_self)
        self.assertIn(self.menu_self, self._visible_menus(self.user_self))
        for user in self.user_basic | self.user_public:
            with self.subTest(user=user.login):
                self.assertNotIn(self.menu_self, self._visible_menus(user))

    def test_directory_menu_visibility(self):
        self.assertEqual(self.menu_directory.groups_id, self.group_public)
        self.assertIn(self.menu_directory, self._visible_menus(self.user_public))
        for user in self.user_basic | self.user_self:
            with self.subTest(user=user.login):
                self.assertNotIn(self.menu_directory, self._visible_menus(user))

    def test_base_menus_restricted_to_group(self):
        visible_menus = self._visible_menus(self.user_basic)
        for menu in self.base_menus:
            with self.subTest(menu=menu.name):
                self.assertEqual(menu.groups_id, self.group_base_menu)
                self.assertNotIn(menu, visible_menus)

    def test_base_menus_visible_with_group(self):
        visible_menus = self._visible_menus(self.user_base_menu)
        for xmlid in (
            "mail.menu_root_discuss",
            "calendar.mail_menu_calendar",
            "contacts.menu_contacts",
            "hr_holidays.menu_hr_holidays_root",
            "hr_expense.menu_hr_expense_root",
        ):
            with self.subTest(menu=xmlid):
                self.assertIn(self.env.ref(xmlid), visible_menus)
