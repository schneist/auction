auction   lanes-2027-q1 · Truckload lanes Q1 2027 (synthetic example) (procurement, EUR)
bidder    acme (supplier)
hash      sha256:389de56d528f05d60e63b32c992d55a12bd7bb486803b22579f5938fc0f85e89

Base prices (you can be awarded any quantity from 0 up to the maximum):
  Truckload Munich to Vienna [muc-vie]: 950.00 EUR per loads/week, at most 20 loads/week
  Truckload Salzburg to Linz [sbg-lnz]: 400.00 EUR per loads/week, at most 10 loads/week
  Truckload Vienna to Munich [vie-muc]: 900.00 EUR per loads/week, at most 20 loads/week

Rules:
  volume-mv: if at least 10 loads/week of Truckload Munich to Vienna [muc-vie]: 50.00 EUR off EVERY unit of Truckload Munich to Vienna [muc-vie] (total quantity discount)
  spend-bonus: if spend on Truckload Munich to Vienna [muc-vie] + Truckload Vienna to Munich [vie-muc] at least 25,000.00 EUR: 1,000.00 EUR off the total (lump-sum discount)
  subcontractor: if at least 9 loads/week of Truckload Salzburg to Linz [sbg-lnz]: 60.00 EUR MORE for each unit above 8 of Truckload Salzburg to Linz [sbg-lnz] (markup, always applies)

What you would receive, for example:
  1 loads/week muc-vie                       950.00 EUR
  9 loads/week muc-vie                     8,550.00 EUR
  10 loads/week muc-vie                    9,000.00 EUR  (rules: volume-mv)
  20 loads/week muc-vie                   18,000.00 EUR  (rules: volume-mv)
  1 loads/week sbg-lnz                       400.00 EUR
  8 loads/week sbg-lnz                     3,200.00 EUR
  9 loads/week sbg-lnz                     3,660.00 EUR  (rules: subcontractor)
  10 loads/week sbg-lnz                    4,120.00 EUR  (rules: subcontractor)
  1 loads/week vie-muc                       900.00 EUR
  20 loads/week vie-muc                   18,000.00 EUR
  20 loads/week muc-vie, 10 loads/week sbg-lnz, 20 loads/week vie-muc      39,120.00 EUR  (rules: spend-bonus, subcontractor, volume-mv)

To confirm, commit exactly this hash. Any change to the bid changes the hash.
