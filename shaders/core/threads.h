// What the pictures of threads hold. tools/fabrics.py writes this file together with them.

// How many meters wide the pictures of a fabric are, the steepest slope, the largest square of a slope and its mean, how deep the relief is
// in meters, the mean share of warp in what is seen, and the mean cosine between the threads and the cloth. `weft` is the share of the
// light that a weft without dye gives back, or 0 where it is dyed as the warp is, `top` the mean height of the warp in the light that comes back and
// `rise` how much that differs. `alike` is how many times the weave repeats across and along the picture, 0 where its threads would show a cut
// anywhere, and below 0 for pile and grain, which show none.
struct Threads { float wide, lean, square, mean, deep, warp, facing, weft, top, rise; float2 alike; };
Threads threads(float wide, float lean, float square, float mean, float deep, float warp, float facing, float weft, float top, float rise, float across, float along) {
    Threads t;
    t.wide = wide;
    t.lean = lean;
    t.square = square;
    t.mean = mean;
    t.deep = deep;
    t.warp = warp;
    t.facing = facing;
    t.weft = weft;
    t.top = top;
    t.rise = rise;
    t.alike = float2(across, along);
    return t;
}
Threads threads_of(uint fabric) {
    switch (fabric) {
        case FABRIC_COTTON: return threads(0.045f, 0.5851f, 0.4114f, 0.07901f, 0.00007519f, 0.62f, 0.9645f, 0.0f, 0.5388f, 0.208f, 0.0f, 0.0f);
        case FABRIC_TWILL: return threads(0.045f, 0.6361f, 0.5576f, 0.1353f, 0.0001523f, 0.67f, 0.9423f, 0.0f, 0.4907f, 0.2218f, 0.0f, 0.0f);
        case FABRIC_DENIM: return threads(0.0457f, 1.933f, 3.847f, 0.3408f, 0.0003384f, 0.8302f, 0.8988f, 0.45f, 0.7573f, 0.1417f, 27.0f, 18.0f);
        case FABRIC_JERSEY: return threads(0.045f, 0.7715f, 0.6247f, 0.1051f, 0.00008256f, 0.9054f, 0.9555f, 0.0f, 0.7171f, 0.1748f, 64.0f, 88.0f);
        case FABRIC_RIB: return threads(0.048f, 0.9809f, 0.9656f, 0.1966f, 0.0001878f, 0.9026f, 0.9231f, 0.0f, 0.6964f, 0.2311f, 40.0f, 90.0f);
        case FABRIC_KNIT: return threads(0.054f, 2.21f, 5.365f, 0.3686f, 0.0003746f, 0.9222f, 0.9073f, 0.0f, 0.7678f, 0.1584f, 24.0f, 35.0f);
        case FABRIC_FLEECE: return threads(0.085f, 0.2458f, 0.07031f, 0.01241f, 0.0004898f, 0.5f, 0.9939f, 0.0f, 0.4918f, 0.1806f, -1.0f, -1.0f);
        case FABRIC_WOOL: return threads(0.075f, 0.2095f, 0.0492f, 0.008248f, 0.0002746f, 0.5f, 0.9959f, 0.0f, 0.5086f, 0.1826f, -1.0f, -1.0f);
        case FABRIC_CORDUROY: return threads(0.06f, 0.705f, 0.5568f, 0.157f, 0.0005361f, 0.5f, 0.933f, 0.0f, 0.5181f, 0.2285f, 0.0f, 0.0f);
        case FABRIC_NYLON: return threads(0.0265f, 0.3377f, 0.1519f, 0.05802f, 0.00003467f, 0.5004f, 0.9726f, 0.0f, 0.6062f, 0.2477f, 61.0f, 48.0f);
        case FABRIC_SATIN: return threads(0.04f, 0.3631f, 0.1344f, 0.01692f, 0.00003837f, 0.92f, 0.9918f, 0.0f, 0.5293f, 0.1746f, 0.0f, 0.0f);
        case FABRIC_LINEN: return threads(0.06f, 0.5883f, 0.5162f, 0.1101f, 0.0002596f, 0.5f, 0.9515f, 0.0f, 0.4958f, 0.1816f, 0.0f, 0.0f);
        case FABRIC_LEATHER: return threads(0.09f, 0.1402f, 0.02375f, 0.003577f, 0.00002977f, 0.5f, 0.9982f, 0.0f, 0.5724f, 0.1955f, -1.0f, -1.0f);
        case FABRIC_SILK: return threads(0.0269f, 0.2167f, 0.066f, 0.0229f, 0.00002269f, 0.5085f, 0.9888f, 0.0f, 0.5236f, 0.2102f, 90.0f, 62.0f);
        default: return threads(1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.5f, 1.0f, 0.0f, 0.5f, 0.0f, 0.0f, 0.0f);
    }
}
