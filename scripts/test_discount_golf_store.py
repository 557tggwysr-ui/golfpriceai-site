"""python3 scripts/test_discount_golf_store.py: the shop's names, rewritten in our usual style."""
import update_deals as u

C = u.dgs_clean_name
assert C("Ping G430 Max Driver - Hand:Left-Loft:9.0*-Shaft:Alta CB Black-Flex:Stiff", "driver") == \
    "Ping G430 Max Driver - Left Hand - 9.0\u00b0 - Alta CB Black - Stiff Flex"
assert C("KING Cobra Snakebite Wedge - Hand:Left-Loft:52.08-Grind:Versatile-Flex:Stiff", "wedge") == \
    "KING Cobra Snakebite Wedge - Left Hand - 52\u00b0/08 - Versatile - Stiff Flex"
assert C("Callaway Apex Ai200 Golf Irons - Steel Shaft - Hand:Right-Set:5-PW (6 Irons)-Flex:Regular-Add A Matching Club + \u00a3100:SW, Reg", "irons") == \
    "Callaway Apex Ai200 Golf Irons - Steel Shaft - Right Hand - 5-PW (6 Irons) - Regular Flex"
assert C("Odyssey DFX #1 CH Golf Putter - Hand:Right-Putter Length:33\"-Grip Options:Odyssey Pistol Grip", "putter") == \
    "Odyssey DFX #1 CH Golf Putter - Right Hand - 33\""
assert C("Cobra RAD-S Golf Package Set - RAD-S Driver:10.5*, UST, Regular Flex-RAD-S Fairway Wood:3Wood 15*, UST", "sets") == "Cobra RAD-S Golf Package Set"
assert C("Puma Front 9 Flexfit Cap - Size:M/L", "apparel") == "Puma Front 9 Flexfit Cap - Size M/L"
assert C("Titleist Pro V1 Golf Balls - White", "ball") == "Titleist Pro V1 Golf Balls - White"
assert u.extract_loft(C("X - Loft:52.08-Grind:V", "wedge")) == "52\u00b0"
print("ok")
