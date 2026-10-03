"""Tests unitarios para _generate_ocr_variants() — función pura, sin DB."""

from search_service.db.repository import _generate_ocr_variants


class TestGenerateOcrVariants:
    """Tests para la generación de variantes OCR."""

    def test_n_to_enie_simple(self):
        """Una 'n' se reemplaza por 'ñ' como variante prioritaria."""
        variants = _generate_ocr_variants("Mecarana")
        assert "Mecaraña" in variants

    def test_n_to_enie_mayuscula(self):
        """Mayúscula N→Ñ también genera variante."""
        variants = _generate_ocr_variants("MANANA")
        assert "MAÑANA" in variants

    def test_multiple_n_positions(self):
        """Múltiples 'n' generan combinaciones (n/ñ en cada posición)."""
        variants = _generate_ocr_variants("nana")
        # Debe incluir combinaciones: ñana, naña, ñaña
        assert "ñana" in variants
        assert "naña" in variants
        assert "ñaña" in variants

    def test_accent_expansion_a(self):
        """Vocal 'a' genera variantes con á, à, â, ã."""
        variants = _generate_ocr_variants("cana")
        # Prioridad 1: n→ñ da "caña"
        assert "caña" in variants
        # Prioridad 2: a→á/à/â/ã da variantes con acentos en 'a'
        accent_variants = [v for v in variants if "á" in v or "à" in v or "â" in v or "ã" in v]
        assert len(accent_variants) > 0

    def test_accent_expansion_e(self):
        """Vocal 'e' genera variantes con é, è, ê."""
        variants = _generate_ocr_variants("elem")
        accent_variants = [v for v in variants if "é" in v or "è" in v or "ê" in v]
        assert len(accent_variants) > 0

    def test_accent_expansion_i(self):
        """Vocal 'i' genera variantes con í, ì, î."""
        variants = _generate_ocr_variants("lira")
        accent_variants = [v for v in variants if "í" in v or "ì" in v or "î" in v]
        assert len(accent_variants) > 0

    def test_accent_expansion_o(self):
        """Vocal 'o' genera variantes con ó, ò, ô, õ."""
        variants = _generate_ocr_variants("coro")
        accent_variants = [v for v in variants if "ó" in v or "ò" in v or "ô" in v or "õ" in v]
        assert len(accent_variants) > 0

    def test_accent_expansion_u(self):
        """Vocal 'u' genera variantes con ú, ù, û, ü."""
        variants = _generate_ocr_variants("curu")
        accent_variants = [v for v in variants if "ú" in v or "ù" in v or "û" in v or "ü" in v]
        assert len(accent_variants) > 0

    def test_no_substitutable_chars_returns_empty(self):
        """Nombre sin caracteres sustituibles retorna lista vacía."""
        variants = _generate_ocr_variants("BF")
        assert variants == []

    def test_limit_30_variants(self):
        """La explosión combinatoria se limita a 30 variantes."""
        # Nombre con muchas vocales para forzar explosión
        variants = _generate_ocr_variants("aeiou aeiou aeiou")
        assert len(variants) <= 30

    def test_original_name_excluded(self):
        """La variante original (sin cambios) nunca se incluye."""
        variants = _generate_ocr_variants("cana")
        assert "cana" not in variants

    def test_empty_string_returns_empty(self):
        """String vacío retorna lista vacía."""
        variants = _generate_ocr_variants("")
        assert variants == []

    def test_priority_order_n_before_accents(self):
        """Las variantes n→ñ aparecen antes que las de acentos."""
        variants = _generate_ocr_variants("cana")
        # "caña" (n→ñ) debe estar antes que "cána" (a→á)
        n_variant_idx = variants.index("caña")
        accent_variants = [i for i, v in enumerate(variants) if "á" in v or "à" in v]
        if accent_variants:
            assert n_variant_idx < accent_variants[0]
