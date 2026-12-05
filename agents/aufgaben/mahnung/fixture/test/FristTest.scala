class FristTest extends munit.FunSuite:
  test("ueberfaellig"):
    assertEquals(Frist.ueberfaellig(30), true)
    assertEquals(Frist.ueberfaellig(29), false)
