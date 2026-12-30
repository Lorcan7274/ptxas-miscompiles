// nvcc -arch=sm_89 -c crash.cu   -> ptxas dies with SIGSEGV (default -O3; also -O1, -O2). -Xptxas -O0 compiles.
#include <math.h>
extern "C" __global__ void k(const float* x, const float* y, float* o, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x; if (i >= n) return;
    float c = copysignf(x[i], y[i]); float s = 0;
    for (int j = 0; j < 4; ++j) { if (__float_as_int(c) == 0) break; s += c; c = copysignf(c * 0.5f, s); }
    o[i] = s;
}
