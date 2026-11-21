from django.test import SimpleTestCase

from orders.delivery_tiers import quote_delivery


class DeliveryTiersP7Tests(SimpleTestCase):

    def quote(self, **changes):
        values = {
            "distance_km": 5,
            "weight_grams": 1000,
            "pickup_count": 1,
        }
        values.update(changes)
        return quote_delivery(**values)

    def test_quatre_paliers(self):
        cases = [
            ("3", 1000),
            ("3.1", 1500),
            ("6", 1500),
            ("6.1", 2000),
            ("10", 2000),
            ("10.1", 2500),
            ("15", 2500),
        ]
        for distance, moto in cases:
            with self.subTest(distance=distance):
                result = self.quote(distance_km=distance)
                self.assertEqual(
                    result["moto_cost_fcfa"], moto
                )

    def test_collecte_forfaitaire(self):
        one = self.quote(pickup_count=1)
        four = self.quote(pickup_count=4)

        self.assertEqual(one["collection_cost_fcfa"], 1000)
        self.assertEqual(four["collection_cost_fcfa"], 1000)
        self.assertEqual(
            one["delivery_cost_fcfa"],
            four["delivery_cost_fcfa"],
        )

    def test_collecte_deja_incluse(self):
        result = self.quote(
            collection_included_in_moto=True
        )
        self.assertEqual(result["moto_cost_fcfa"], 1500)
        self.assertEqual(result["collection_cost_fcfa"], 0)
        self.assertEqual(result["delivery_cost_fcfa"], 1500)

    def test_supplement_poids(self):
        result = self.quote(weight_grams=3000)
        self.assertEqual(
            result["weight_surcharge_fcfa"], 300
        )
        self.assertEqual(result["delivery_cost_fcfa"], 2800)

    def test_limites_necessitent_un_devis(self):
        for values in [
            {"distance_km": 16},
            {"weight_grams": 5001},
        ]:
            with self.subTest(values=values):
                result = self.quote(**values)
                self.assertTrue(result["quote_required"])
                self.assertIsNone(
                    result["delivery_cost_fcfa"]
                )

    def test_entrees_invalides(self):
        for values in [
            {"distance_km": -1},
            {"distance_km": "NaN"},
            {"distance_km": "Infinity"},
            {"distance_km": True},
            {"pickup_count": 0},
            {"weight_grams": -1},
            {"collection_included_in_moto": "oui"},
        ]:
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    self.quote(**values)
