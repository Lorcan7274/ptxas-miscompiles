#include <cmath>
#include <cstring>
#include <cstdint>

__global__ void k(const float* in, float* out) {
    float x = in[0], y = in[1];
    float c = copysignf(x, y);
    bool z = __float_as_int(c) == 0;
    float r = z ? 1.0f : c;
    out[0] = r;
    if (!z) out[1] = r + 1.0f;
}
