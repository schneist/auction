class GebuehrTest extends munit.FunSuite:
  test("betrag"):
    assertEquals(Gebuehr.betrag(1), 5)
    assertEquals(Gebuehr.betrag(3), 15)
