auction   agents-trial-6 · Coordination trial 6: orders compete for scarce capacity, in the bid language (procurement, USD)
round     sha256:2fc680fadeec63fefd068bfe80172c88a09255f065a65f962292874df4bb0e18
solver    HiGHS 1.16.0, threads 1, seed 0
status    optimal

haiku receives 14.4400 USD (bid sha256:7a7ca0f3…)
   1 1000 runs Order b, stage reparatur [b-reparatur]
   1 1000 runs Order c, stage bericht [c-bericht]
   1 1000 runs Order c, stage reparatur [c-reparatur]
   rules applied: none
opus receives 112.7956 USD (bid sha256:64f128da…)
   1 1000 runs Order a, stage bericht [a-bericht]
   1 1000 runs Order a, stage reparatur [a-reparatur]
   1 1000 runs Order b, stage bericht [b-bericht]
   rules applied: none

total     127.2356 USD (pay-as-bid)

a-reparatur1 of 1 1000 runs needed
a-bericht 1 of 1 1000 runs needed
b-reparatur1 of 1 1000 runs needed
b-bericht 1 of 1 1000 runs needed
c-reparatur1 of 1 1000 runs needed
c-bericht 1 of 1 1000 runs needed
requirement frist-a: millis (sum over a-bericht, a-reparatur) at most 40000, met
requirement frist-b: millis (sum over b-bericht, b-reparatur) at most 60000, met
requirement frist-c: millis (sum over c-bericht, c-reparatur) at most 60000, missed, counted at 20.0000 USD

missed requirements count 20.0000 USD for the buyer; with the payments 147.2356 USD
