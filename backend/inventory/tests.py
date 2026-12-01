from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from catalog.models import Category, Medication
from notifications.models import Notification
from pharmacies.models import Pharmacy, PharmacyStaff

from .models import PurchaseOrder, StockBatch, StockMovement, Supplier
from .services import deduct_stock_fefo, get_available_stock

User = get_user_model()


class InventoryTests(APITestCase):
    def setUp(self):
        self.owner_a = User.objects.create_user(
            email="ownera@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )
        self.inv_mgr_a = User.objects.create_user(
            email="invmgr@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )
        self.cashier_a = User.objects.create_user(
            email="cashier@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )
        self.owner_b = User.objects.create_user(
            email="ownerb@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )

        self.pharmacy_a = Pharmacy.objects.create(
            name="Pharmacy A",
            owner=self.owner_a,
            license_number="PPB-INV-A",
            phone_number="+254700000001",
            address="Road A",
            city="Nairobi",
        )
        self.pharmacy_b = Pharmacy.objects.create(
            name="Pharmacy B",
            owner=self.owner_b,
            license_number="PPB-INV-B",
            phone_number="+254700000002",
            address="Road B",
            city="Kisumu",
        )
        PharmacyStaff.objects.create(
            pharmacy=self.pharmacy_a, user=self.owner_a, role=PharmacyStaff.Role.OWNER
        )
        PharmacyStaff.objects.create(
            pharmacy=self.pharmacy_a,
            user=self.inv_mgr_a,
            role=PharmacyStaff.Role.INVENTORY_MANAGER,
        )
        PharmacyStaff.objects.create(
            pharmacy=self.pharmacy_a, user=self.cashier_a, role=PharmacyStaff.Role.CASHIER
        )
        PharmacyStaff.objects.create(
            pharmacy=self.pharmacy_b, user=self.owner_b, role=PharmacyStaff.Role.OWNER
        )

        self.cat_a = Category.objects.create(pharmacy=self.pharmacy_a, name="Pain Relief")
        self.cat_b = Category.objects.create(pharmacy=self.pharmacy_b, name="Pain Relief")

        self.med_a = Medication.objects.create(
            pharmacy=self.pharmacy_a,
            category=self.cat_a,
            name="Ibuprofen",
            sku="IBU-400",
            unit_price=Decimal("120.00"),
        )
        self.med_b = Medication.objects.create(
            pharmacy=self.pharmacy_b,
            category=self.cat_b,
            name="Ibuprofen",
            sku="IBU-400",
            unit_price=Decimal("130.00"),
        )
        self.today = timezone.localdate()

    def test_cashier_cannot_manage_batches_but_can_check_workspace_availability(self):
        StockBatch.objects.create(
            pharmacy=self.pharmacy_a,
            medication=self.med_a,
            batch_number="B-ACTIVE",
            quantity=25,
            expiry_date=self.today + timedelta(days=90),
        )
        StockBatch.objects.create(
            pharmacy=self.pharmacy_a,
            medication=self.med_a,
            batch_number="B-EXPIRED",
            quantity=100,
            expiry_date=self.today - timedelta(days=1),
        )

        # Unauthenticated rejected
        anon_avail = self.client.get(
            reverse("inventory:medication-availability", args=[self.med_a.id])
        )
        self.assertEqual(anon_avail.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=self.cashier_a)
        batches_resp = self.client.get(reverse("inventory:batch-list"))
        self.assertEqual(batches_resp.status_code, status.HTTP_403_FORBIDDEN)

        avail_resp = self.client.get(
            reverse("inventory:medication-availability", args=[self.med_a.id])
        )
        self.assertEqual(avail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(avail_resp.data["available_quantity"], 25)
        self.assertTrue(avail_resp.data["in_stock"])

        # Cashier cannot inspect Pharmacy B's medication availability
        cross_avail = self.client.get(
            reverse("inventory:medication-availability", args=[self.med_b.id])
        )
        self.assertEqual(cross_avail.status_code, status.HTTP_404_NOT_FOUND)

    def test_cross_tenant_batch_isolation_and_adjustments(self):
        batch_b = StockBatch.objects.create(
            pharmacy=self.pharmacy_b,
            medication=self.med_b,
            batch_number="B-OTHER",
            quantity=50,
            expiry_date=self.today + timedelta(days=90),
        )

        self.client.force_authenticate(user=self.inv_mgr_a)

        # Cannot create a batch for Pharmacy B's medication
        cross_create = self.client.post(
            reverse("inventory:batch-list"),
            {
                "medication": self.med_b.id,
                "batch_number": "BAD-01",
                "quantity": 10,
                "expiry_date": (self.today + timedelta(days=60)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(cross_create.status_code, status.HTTP_400_BAD_REQUEST)

        # Cannot access Pharmacy B's batch
        cross_get = self.client.get(reverse("inventory:batch-detail", args=[batch_b.id]))
        self.assertEqual(cross_get.status_code, status.HTTP_404_NOT_FOUND)

        create_resp = self.client.post(
            reverse("inventory:batch-list"),
            {
                "medication": self.med_a.id,
                "batch_number": "BATCH-01",
                "quantity": 30,
                "reorder_level": 10,
                "unit_cost": "65.00",
                "expiry_date": (self.today + timedelta(days=60)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        batch_id = create_resp.data["id"]

        adjust_resp = self.client.post(
            reverse("inventory:batch-adjust", args=[batch_id]),
            {
                "movement_type": StockMovement.MovementType.ADJUSTMENT,
                "quantity_change": -5,
                "reason": "Damaged blister pack",
            },
            format="json",
        )
        self.assertEqual(adjust_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(adjust_resp.data["quantity"], 25)
        self.assertEqual(StockMovement.objects.filter(batch_id=batch_id).count(), 2)

    def test_supplier_and_purchase_order_receive_flow_and_isolation(self):
        supplier_b = Supplier.objects.create(
            pharmacy=self.pharmacy_b,
            name="MedSupply Kenya",
        )

        self.client.force_authenticate(user=self.inv_mgr_a)
        sup_resp = self.client.post(
            reverse("inventory:supplier-list"),
            {
                "name": "MedSupply Kenya",
                "contact_person": "John Mwangi",
                "phone_number": "+254722000111",
            },
            format="json",
        )
        self.assertEqual(sup_resp.status_code, status.HTTP_201_CREATED)
        supplier_a_id = sup_resp.data["id"]

        # Cannot create PO using Pharmacy B's supplier
        cross_po = self.client.post(
            reverse("inventory:purchase-order-list"),
            {
                "supplier": supplier_b.id,
                "items": [
                    {
                        "medication": self.med_a.id,
                        "quantity": 40,
                        "unit_cost": "55.00",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(cross_po.status_code, status.HTTP_400_BAD_REQUEST)

        # Create PO in Pharmacy A
        po_resp = self.client.post(
            reverse("inventory:purchase-order-list"),
            {
                "supplier": supplier_a_id,
                "items": [
                    {
                        "medication": self.med_a.id,
                        "quantity": 40,
                        "unit_cost": "55.00",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(po_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(po_resp.data["total_cost"]), Decimal("2200.00"))
        po_id = po_resp.data["id"]

        cross_receive = self.client.post(
            reverse("inventory:purchase-order-receive", args=[po_id]),
            {
                "item_batches": [
                    {
                        "medication": self.med_b.id,
                        "batch_number": "FOREIGN-BATCH",
                        "expiry_date": (self.today + timedelta(days=365)).isoformat(),
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(cross_receive.status_code, status.HTTP_400_BAD_REQUEST)

        # Receive PO -> creates StockBatch + StockMovement(PURCHASE) + owner notification
        receive_resp = self.client.post(
            reverse("inventory:purchase-order-receive", args=[po_id]),
            {
                "item_batches": [
                    {
                        "medication": self.med_a.id,
                        "batch_number": "PO-BATCH-01",
                        "expiry_date": (self.today + timedelta(days=365)).isoformat(),
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(receive_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(receive_resp.data["status"], PurchaseOrder.Status.RECEIVED)
        self.assertEqual(get_available_stock(self.med_a.id, pharmacy_id=self.pharmacy_a.id), 40)
        self.assertTrue(
            StockMovement.objects.filter(
                pharmacy=self.pharmacy_a,
                movement_type=StockMovement.MovementType.PURCHASE,
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.owner_a,
                notification_type=Notification.Type.INVENTORY,
            ).exists()
        )

    def test_fefo_deduction_uses_soonest_expiring_non_expired_batch_first(self):
        StockBatch.objects.create(
            pharmacy=self.pharmacy_a,
            medication=self.med_a,
            batch_number="B-EXPIRED",
            quantity=50,
            expiry_date=self.today - timedelta(days=2),
        )
        soon_batch = StockBatch.objects.create(
            pharmacy=self.pharmacy_a,
            medication=self.med_a,
            batch_number="B-SOON",
            quantity=10,
            expiry_date=self.today + timedelta(days=15),
        )
        later_batch = StockBatch.objects.create(
            pharmacy=self.pharmacy_a,
            medication=self.med_a,
            batch_number="B-LATER",
            quantity=20,
            expiry_date=self.today + timedelta(days=120),
        )

        self.assertEqual(get_available_stock(self.med_a.id, pharmacy_id=self.pharmacy_a.id), 30)
        deduct_stock_fefo(
            self.med_a.id,
            15,
            performed_by=self.owner_a,
            reason="Order #1",
            pharmacy_id=self.pharmacy_a.id,
        )

        soon_batch.refresh_from_db()
        later_batch.refresh_from_db()
        self.assertEqual(soon_batch.quantity, 0)
        self.assertEqual(later_batch.quantity, 15)

        with self.assertRaises(ValidationError):
            deduct_stock_fefo(self.med_a.id, 20, pharmacy_id=self.pharmacy_a.id)
