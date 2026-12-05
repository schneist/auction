class EtikettTest extends munit.FunSuite:
  test("text"):
    assertEquals(Etikett.text("Schraube", 3), "Schraube: 3 EUR")
