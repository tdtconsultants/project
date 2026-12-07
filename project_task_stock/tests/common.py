# Copyright 2022 Tecnativa - Víctor Martínez
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.tests import Form, common
from odoo.tests.common import new_test_user

from odoo.addons.base.tests.common import DISABLED_MAIL_CONTEXT


class TestProjectStockBase(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, **DISABLED_MAIL_CONTEXT))
        # On a client's database with automated valuation, scrapping posts an entry
        # that needs accounts the test category doesn't have: value it at closing.
        categ_vals = {"name": "Task material test"}
        if "property_valuation" in cls.env["product.category"]._fields:
            categ_vals["property_valuation"] = "periodic"
        categ = cls.env["product.category"].create(categ_vals)
        product_vals = {"type": "consu", "is_storable": True, "categ_id": categ.id}
        cls.product_a = cls.env["product.product"].create(
            dict(product_vals, name="Test product A", standard_price=10)
        )
        cls.product_b = cls.env["product.product"].create(
            dict(product_vals, name="Test product B", standard_price=20)
        )
        cls.product_c = cls.env["product.product"].create(
            dict(product_vals, name="Test product C", standard_price=0)
        )
        # 19.0 installs no demo data: the tests make the records the demo gave.
        warehouse = cls.env["stock.warehouse"].search(
            [("company_id", "=", cls.env.company.id)], limit=1
        )
        cls.picking_type = cls.env["stock.picking.type"].create(
            {
                "name": "Task material",
                "sequence_code": "TM",
                "code": "outgoing",
                "warehouse_id": warehouse.id,
                "default_location_src_id": warehouse.lot_stock_id.id,
                "default_location_dest_id": cls.env.ref(
                    "stock.stock_location_customers"
                ).id,
            }
        )
        cls.location = cls.picking_type.default_location_src_id
        cls.location_dest = cls.picking_type.default_location_dest_id
        cls.plan = cls.env["account.analytic.plan"].create(
            {
                "name": "Projects Plan",
            }
        )
        cls.analytic_account = cls.env["account.analytic.account"].create(
            {
                "name": "Test account",
                "plan_id": cls.plan.id,
            },
        )
        cls.analytic_account_2 = cls.analytic_account.copy(
            {
                "name": "Test account 2",
                "plan_id": cls.plan.id,
            }
        )
        cls.project = cls.env["project.project"].create(
            {
                "name": "Task material",
                "picking_type_id": cls.picking_type.id,
                "location_id": cls.location.id,
                "location_dest_id": cls.location_dest.id,
                "stock_analytic_date": "1990-01-01",
                "account_id": cls.analytic_account.id,
            }
        )
        cls.stage_in_progress = cls.env["project.task.type"].create(
            {
                "name": "In Progress",
                "sequence": 10,
                "use_stock_moves": True,
                "project_ids": [(4, cls.project.id)],
            }
        )
        cls.stage_done = cls.env["project.task.type"].create(
            {
                "name": "Done",
                "sequence": 20,
                "use_stock_moves": True,
                "done_stock_moves": True,
                "project_ids": [(4, cls.project.id)],
            }
        )
        group_stock_user = "stock.group_stock_user"
        cls.basic_user = new_test_user(
            cls.env,
            login="basic-user",
            groups="project.group_project_user,%s" % group_stock_user,
        )
        new_test_user(
            cls.env,
            login="manager-user",
            groups="project.group_project_manager,%s,analytic.group_analytic_accounting"
            % group_stock_user,
        )
        new_test_user(
            cls.env,
            login="project-task-user",
            groups="project.group_project_user,stock.group_stock_user",
        )

    def _prepare_context_task(self):
        return {
            "default_project_id": self.project.id,
            "default_stage_id": self.stage_in_progress.id,
            # We need to set default values according to compute store fields
            "default_location_id": self.project.location_id.id,
            "default_location_dest_id": self.project.location_dest_id.id,
            "default_picking_type_id": self.project.picking_type_id.id,
        }

    def _create_task(self, products):
        task_form = Form(
            self.env["project.task"].with_context(**self._prepare_context_task(self))
        )
        task_form.name = "Test task"
        # Save task to use default_get() correctlly in stock.moves
        task_form.save()
        for product in products:
            with task_form.move_ids.new() as move_form:
                move_form.product_id = product[0]
                move_form.product_uom_qty = product[1]
        return task_form.save()
