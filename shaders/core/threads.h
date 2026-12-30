// What the pictures of threads hold. tools/fabrics.py writes this file together with them.

// How many meters wide the pictures of a fabric are, the steepest slope, the largest square of a slope and its mean, how deep the relief is
// in meters, the mean share of warp in what is seen, and how much of the light its slopes give back. `weft` is the share of the
// light that a weft without dye gives back, or 0 where it is dyed as the warp is, `top` the mean height of the warp in the light that comes back and
// `rise` how much that differs. `uneven` is how much the light of a dark cloth spreads around its mean over 2 millimeters, since yarn is thicker here and thinner there. `alike` is
// how many times the weave repeats across and along the picture, 0 where its threads would show a cut anywhere, and below 0 for pile and grain, which show none.
struct Threads { float wide, lean, square, mean, deep, warp, facing, weft, top, rise, uneven; float2 alike; };
Threads threads(float wide, float lean, float square, float mean, float deep, float warp, float facing, float weft, float top, float rise, float uneven, float across, float along) {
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
    t.uneven = uneven;
    t.alike = float2(across, along);
    return t;
}
Threads threads_of(uint fabric) {
    switch (fabric) {
        case FABRIC_COTTON: return threads(0.045f, 0.5851f, 0.4114f, 0.07901f, 0.00007519f, 0.62f, 0.9734f, 0.0f, 0.5388f, 0.208f, 0.0f, 0.0f, 0.0f);
        case FABRIC_TWILL: return threads(0.045f, 0.6361f, 0.5576f, 0.1353f, 0.0001523f, 0.67f, 0.955f, 0.0f, 0.4907f, 0.2218f, 0.0f, 0.0f, 0.0f);
        case FABRIC_DENIM: return threads(0.0457f, 1.574f, 2.572f, 0.2766f, 0.0002717f, 0.9049f, 0.9365f, 0.8f, 0.5681f, 0.2347f, 0.0f, 27.0f, 18.0f);
        case FABRIC_JERSEY: return threads(0.045f, 0.9228f, 0.8531f, 0.1984f, 0.00009381f, 0.6226f, 0.9445f, 0.0f, 0.641f, 0.2224f, 0.019f, 64.0f, 96.0f);
        case FABRIC_RIB: return threads(0.048f, 0.8658f, 0.755f, 0.142f, 0.0001781f, 0.9489f, 0.9593f, 0.0f, 0.6945f, 0.244f, 0.0f, 40.0f, 90.0f);
        case FABRIC_KNIT: return threads(0.054f, 2.186f, 5.256f, 0.339f, 0.000374f, 0.9297f, 0.9413f, 0.0f, 0.7721f, 0.1552f, 0.0f, 24.0f, 35.0f);
        case FABRIC_FLEECE: return threads(0.085f, 0.2458f, 0.07031f, 0.01241f, 0.0004898f, 0.5f, 0.9954f, 0.0f, 0.4918f, 0.1806f, 0.0f, -1.0f, -1.0f);
        case FABRIC_WOOL: return threads(0.075f, 0.2095f, 0.0492f, 0.008248f, 0.0002746f, 0.5f, 0.9969f, 0.0f, 0.5086f, 0.1826f, 0.0f, -1.0f, -1.0f);
        case FABRIC_CORDUROY: return threads(0.06f, 0.705f, 0.5568f, 0.157f, 0.0005361f, 0.5f, 0.9501f, 0.0f, 0.5181f, 0.2285f, 0.0f, 0.0f, 0.0f);
        case FABRIC_NYLON: return threads(0.0265f, 0.3377f, 0.1519f, 0.05802f, 0.00003467f, 0.5004f, 0.9796f, 0.0f, 0.6062f, 0.2477f, 0.0f, 61.0f, 48.0f);
        case FABRIC_SATIN: return threads(0.04f, 0.3631f, 0.1344f, 0.01692f, 0.00003837f, 0.92f, 0.9936f, 0.0f, 0.5293f, 0.1746f, 0.0f, 0.0f, 0.0f);
        case FABRIC_LINEN: return threads(0.06f, 0.5883f, 0.5162f, 0.1101f, 0.0002596f, 0.5f, 0.9631f, 0.0f, 0.4958f, 0.1816f, 0.0f, 0.0f, 0.0f);
        case FABRIC_LEATHER: return threads(0.09f, 0.1402f, 0.02375f, 0.003577f, 0.00002977f, 0.5f, 0.9985f, 0.0f, 0.5724f, 0.1955f, 0.0f, -1.0f, -1.0f);
        case FABRIC_SILK: return threads(0.0269f, 0.2167f, 0.066f, 0.0229f, 0.00002269f, 0.5085f, 0.9916f, 0.0f, 0.5236f, 0.2102f, 0.0f, 90.0f, 62.0f);
        default: return threads(1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.5f, 1.0f, 0.0f, 0.5f, 0.0f, 0.0f, 0.0f, 0.0f);
    }
}
