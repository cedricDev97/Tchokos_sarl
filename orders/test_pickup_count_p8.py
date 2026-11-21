"""Tests P8 : fournisseurs distincts."""

from django.test import SimpleTestCase

from orders.pickup_count import count_distinct_suppliers


class PickupCountP8Tests(SimpleTestCase):

    def test_un_fournisseur(self):
        self.assertEqual(
            count_distinct_suppliers([1]), 1
        )

    def test_plusieurs_articles_meme_fournisseur(self):
        self.assertEqual(
            count_distinct_suppliers([1, 1, 1]), 1
        )

    def test_trois_fournisseurs(self):
        self.assertEqual(
            count_distinct_suppliers([1, 2, 3]), 3
        )

    def test_fournisseurs_repetes(self):
        self.assertEqual(
            count_distinct_suppliers([1, 2, 1, 3, 2]), 3
        )

    def test_fournisseur_inconnu(self):
        self.assertIsNone(
            count_distinct_suppliers([1, None])
        )

    def test_identifiant_zero(self):
        self.assertIsNone(
            count_distinct_suppliers([0])
        )

    def test_booleen_refuse(self):
        self.assertIsNone(
            count_distinct_suppliers([True])
        )

    def test_panier_vide(self):
        self.assertIsNone(
            count_distinct_suppliers([])
        )
