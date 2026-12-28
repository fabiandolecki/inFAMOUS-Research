# Empire City collision and model placement

The first question for a map swap is whether the walkable surfaces and visible models occupy the same space. Current evidence covers the first game. Compatibility with the second game remains untested.

## C18 collision

The [cell notes](aftershock-mod/EMPIRE_CITY.md) identify a PACK v8 merged_phys payload with 112-byte records. The [polygon reader](aftershock-mod/tools/ec_collision.py) checks edge and tree topology. The [regression tests](aftershock-mod/tests/test_ec_collision.py) specify these expected results for the original staged C18 input.

| Measurement | Expected |
| --- | ---: |
| Records | 106 |
| Active planes | 9,551 |
| Faces exported | 9,489 |
| Directed edges | 33,142 |
| Maximum plane error | Below 0.001 |

For a smaller check, record 52 points to vertices at payload offset 0xB1E80. Its first face is a triangle and its third is a quad. A triangle-only reader would lose the original polygon boundaries. The tests also check that corrupt pointers, reciprocal edges, planes and tree links trigger rejection.

## Embedded collision and visible models

A32 provides a separate check for object placement. The embedded collision test expects 19 records under WF_BFP_G_1001, including PHYS_BUILDING_ROOF at index 2. It records 99 local vertex hits and one candidate scene instance, 870. Local overlap alone cannot establish correct world placement.

## Next experiment

1. Compare the [embedded reader](aftershock-mod/tools/ec_collision_embedded.py) with the [alignment code](aftershock-mod/tools/ec_collision_alignment.py). Record the local transform and each parent transform separately.
2. Measure the roof, an adjacent wall and a ground point against the visible model. Log the distance and direction of each discrepancy before and after applying the transform.
3. Repeat on A16 without adjusting the transform to fit that cell. Keep any unresolved differences in the report.
4. Check the second game's record layout and coordinate conventions independently before attempting a transfer.

The counts above come from existing project records. Reproducing the tests requires local data excluded from this archive.
