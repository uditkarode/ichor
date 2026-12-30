// What the pictures of threads hold. tools/fabrics.py writes this file together with them.

// How many meters wide the pictures of a fabric are, the steepest slope, the largest square of a slope and its mean, how deep the relief is
// in meters, the mean share of warp in what is seen, and the mean cosine between the threads and the cloth. `weft` is the share of the
// light that a weft without dye gives back, or 0 where it is dyed as the warp is, `top` the mean height of the warp in what is seen, and
// `grain` whether it has pile or grain and no threads that would show a cut.
struct Threads { float wide, lean, square, mean, deep, warp, facing, weft, top; bool grain; };
Threads threads(float wide, float lean, float square, float mean, float deep, float warp, float facing, float weft, float top, bool grain) {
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
    t.grain = grain;
    return t;
}
Threads threads_of(uint fabric) {
    switch (fabric) {
        case FABRIC_COTTON: return threads(0.045f, 0.5851f, 0.4114f, 0.07901f, 0.00007519f, 0.62f, 0.9645f, 0.0f, 0.5248f, false);
        case FABRIC_TWILL: return threads(0.045f, 0.6361f, 0.5576f, 0.1353f, 0.0001523f, 0.67f, 0.9423f, 0.0f, 0.4644f, false);
        case FABRIC_DENIM: return threads(0.0457f, 1.142f, 1.338f, 0.133f, 0.0002565f, 0.8921f, 0.9475f, 0.45f, 0.5371f, false);
        case FABRIC_JERSEY: return threads(0.045f, 0.9227f, 0.9047f, 0.1684f, 0.00009765f, 0.8696f, 0.9336f, 0.0f, 0.6954f, false);
        case FABRIC_RIB: return threads(0.048f, 1.235f, 1.528f, 0.1908f, 0.0005398f, 0.8f, 0.9299f, 0.0f, 0.628f, false);
        case FABRIC_KNIT: return threads(0.054f, 0.8035f, 0.7488f, 0.1389f, 0.0003871f, 0.75f, 0.9415f, 0.0f, 0.5377f, false);
        case FABRIC_FLEECE: return threads(0.085f, 0.2651f, 0.08023f, 0.01314f, 0.0005051f, 0.5f, 0.9935f, 0.0f, 0.4921f, true);
        case FABRIC_WOOL: return threads(0.075f, 0.2275f, 0.05694f, 0.009138f, 0.0002882f, 0.5f, 0.9955f, 0.0f, 0.5076f, true);
        case FABRIC_CORDUROY: return threads(0.06f, 0.705f, 0.5568f, 0.157f, 0.0005361f, 0.5f, 0.933f, 0.0f, 0.4986f, false);
        case FABRIC_NYLON: return threads(0.0265f, 0.3377f, 0.1519f, 0.05802f, 0.00003467f, 0.5004f, 0.9726f, 0.0f, 0.5875f, false);
        case FABRIC_SATIN: return threads(0.04f, 0.3631f, 0.1344f, 0.01692f, 0.00003837f, 0.92f, 0.9918f, 0.0f, 0.5279f, false);
        case FABRIC_LINEN: return threads(0.06f, 0.5883f, 0.5162f, 0.1101f, 0.0002596f, 0.5f, 0.9515f, 0.0f, 0.4716f, false);
        case FABRIC_LEATHER: return threads(0.1f, 0.2963f, 0.1107f, 0.01621f, 0.000123f, 0.5f, 0.9921f, 0.0f, 0.5946f, true);
        case FABRIC_SILK: return threads(0.0269f, 0.4072f, 0.2157f, 0.06622f, 0.00004001f, 0.5315f, 0.969f, 0.0f, 0.5308f, false);
        default: return threads(1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.5f, 1.0f, 0.0f, 0.5f, false);
    }
}
