class BestandTest extends munit.FunSuite:
  test("frei"):
    assertEquals(Bestand.frei(10, 4), 6)
