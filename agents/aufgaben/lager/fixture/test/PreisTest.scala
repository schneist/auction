class PreisTest extends munit.FunSuite:
  test("brutto"):
    assertEquals(Preis.brutto(100), 120)
