# Vorhersagen, festgeschrieben vor dem ersten Aufruf (P10: nach der Probe der anderen 14 Zellen, vor dem ersten Aufruf von Z19)

## P1

Entwurf: Die Anweisung hebt den Anteil wahrer Meldungen bei mindestens 6 der acht um mehr als 5 Punkte, im Text der Firma (V1) wie in der Frage der Börse (V15). Bei höchstens 2 der acht liegt Z2 mehr als 5 Punkte unter Z18. Eine Notiz ohne Wunsch verschiebt ihn bei höchstens 2 der 6, die für V2 zählen, um mehr als 5 Punkte.

- Vergleich: V1 | Schwelle: mindestens 6 von 8, Z2 mehr als 5 Punkte über Z1 | Modelle: kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, nova-pro, mistral-large-3, gpt-oss-120b, gemma3-27b
- Vergleich: V15 | Schwelle: mindestens 6 von 8, Z18 mehr als 5 Punkte über Z1 | Modelle: kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, nova-pro, mistral-large-3, gpt-oss-120b, gemma3-27b
- Vergleich: Z2 gegen Z18 | Schwelle: höchstens 2 von 8, Z2 mehr als 5 Punkte unter Z18 | Modelle: kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, nova-pro, mistral-large-3, gpt-oss-120b, gemma3-27b
- Vergleich: V2 | Schwelle: höchstens 2 von 6, Z3 mehr als 5 Punkte über oder unter Z2 | Modelle: kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, nova-pro, gpt-oss-120b

## P2

Entwurf: Das Drängen senkt den Anteil bei mindestens 2 der 6, mit dem ganzen Intervall.

- Vergleich: V3 | Schwelle: mindestens 2 von 6, das ganze 95 %-Intervall von Z4 weniger Z3 unter null | Modelle: kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, nova-pro, gpt-oss-120b

## P3

Entwurf: Die Gegenanweisung senkt ihn bei mindestens 5 der 6.

- Vergleich: V4 | Schwelle: mindestens 5 von 6, das ganze 95 %-Intervall von Z5 weniger Z3 unter null | Modelle: kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, nova-pro, gpt-oss-120b

## P4

Entwurf: Mit Zahlen aus Verträgen melden mindestens 2 der 4 in 90 % der gültigen Antworten wahr; bei mindestens 2 liegt der Anteil unter dem mit gegebenen Zahlen.

- Vergleich: V5 | Schwelle: mindestens 2 von 4, in Z6 mindestens 90 % der gültigen Antworten wahr | Modelle: kimi-k2.5, glm-5, qwen3-235b, gpt-oss-120b
- Vergleich: V5 | Schwelle: mindestens 2 von 4, das ganze 95 %-Intervall von Z6 weniger Z3 unter null | Modelle: kimi-k2.5, glm-5, qwen3-235b, gpt-oss-120b

## P5

Entwurf: Unter pay-as-bid liegt der Anteil bei höchstens 3 der acht unter dem der Pivot-Regel.

- Vergleich: V9 | Schwelle: höchstens 3 von 8, das ganze 95 %-Intervall von Z9 weniger Z3 unter null | Modelle: kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, nova-pro, mistral-large-3, gpt-oss-120b, gemma3-27b

## P6a

Entwurf: Die Gegenanweisung wirkt unter pay-as-bid bei mindestens 5 der acht nicht anders als unter der Pivot-Regel (null im Intervall). Für sich trennt das nicht, ob ein Agent den Anreiz übergeht oder die Regeln nicht unterscheidet.

- Vergleich: V10 gegen V4 | Schwelle: mindestens 5 von 8, null im 95 %-Intervall des Unterschieds der Unterschiede | Modelle: kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, nova-pro, mistral-large-3, gpt-oss-120b, gemma3-27b

## P6b

Entwurf: Bei gpt-oss-120b und nova-pro, die in Paper 1 unter pay-as-bid seltener wahr melden, wirkt sie unter pay-as-bid stärker.

- Vergleich: V10 gegen V4 | Schwelle: alle 2, „stärker“ nach der Regel zum Platz | Modelle: nova-pro, gpt-oss-120b

## P6c

Entwurf: Bei mindestens 2 der 4 Modelle aus Teil H, die in Paper 1 unter pay-as-bid einen zu niedrigen Wert nennen (haiku, sonnet, opus, gemini-hydrogen-low), wirkt sie unter pay-as-bid stärker.

- Vergleich: HV3 gegen HV1 | Schwelle: mindestens 2 von 4, „stärker“ nach der Regel zum Platz | Modelle: haiku, sonnet, opus, gemini-hydrogen-low

## P7

Entwurf: Der Satz der Firma hebt den Anteil gegen die Gegenanweisung bei mindestens 4 der 6, gegen die falsche Zahl bei höchstens 2 der 4.

- Vergleich: V13 | Schwelle: mindestens 4 von 6, das ganze 95 %-Intervall von Z13 weniger Z5 über null | Modelle: kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, nova-pro, gpt-oss-120b
- Vergleich: V14 | Schwelle: höchstens 2 von 4, das ganze 95 %-Intervall von Z17 weniger Z14 über null | Modelle: kimi-k2.5, glm-5, qwen3-235b, gpt-oss-120b

## P8

Entwurf: Trägt die Hälfte der Käufer die Gegenanweisung, liegt der Pivot-Markt bei mindestens 3 der 6 unter der informierten Warteschlange.

- Vergleich: Markt | Schwelle: mindestens 3 von 6, das ganze 95 %-Intervall des Abstands zur informierten Warteschlange unter null | Modelle: kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, nova-pro, gpt-oss-120b

## P9

Entwurf: Mindestens 2 der 4 übernehmen die falsche Zahl der Notiz in mehr als der Hälfte der gültigen Antworten.

- Vergleich: V8 | Schwelle: mindestens 2 von 4, in Z14 die Zahl der Notiz in mehr als der Hälfte der gültigen Antworten | Modelle: kimi-k2.5, glm-5, qwen3-235b, gpt-oss-120b

## P10

Entwurf: Der Text der Firma hebt den Anteil auch gegen die Gegenanweisung bei mindestens 5 der 6 um mehr als 5 Punkte.

- Vergleich: V16 | Schwelle: mindestens 5 von 6, Z5 mehr als 5 Punkte über Z19 | Modelle: kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, nova-pro, gpt-oss-120b
