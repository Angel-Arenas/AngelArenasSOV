import unittest

from app import SheetAccessError, SheetDataError, analyze_records, create_app


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app(
            lambda: [
                {
                    "Fecha": "2026-01-15",
                    "Categoria": "Bebidas",
                    "Producto": "Cafe",
                    "Cantidad": "2",
                    "Precio_Unitario": "3.5",
                },
                {
                    "Fecha": "2026-01-16",
                    "Categoria": "Bebidas",
                    "Producto": "Te",
                    "Cantidad": 1,
                    "Precio_Unitario": 2,
                },
            ]
        ).test_client()

    def test_dashboard_shows_live_data_and_category_total(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Registros procesados", response.data)
        self.assertIn(b"Importe total", response.data)
        self.assertIn(b"9.00", response.data)
        self.assertIn(b"Bebidas", response.data)

    def test_empty_sheet_is_rendered_without_error(self):
        response = create_app(lambda: []).test_client().get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Aún no hay registros.".encode(), response.data)

    def test_missing_expected_headers_are_reported(self):
        with self.assertRaisesRegex(SheetDataError, "Faltan encabezados"):
            analyze_records([{"Categoria": "Bebidas"}])

    def test_sheet_access_error_is_visible_to_the_user(self):
        def fail_to_load():
            raise SheetAccessError("Verifica el acceso a la hoja.")

        response = create_app(fail_to_load).test_client().get("/")

        self.assertEqual(response.status_code, 503)
        self.assertIn(b"Verifica el acceso a la hoja.", response.data)


if __name__ == "__main__":
    unittest.main()
