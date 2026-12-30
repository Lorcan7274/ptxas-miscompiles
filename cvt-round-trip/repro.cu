// ptxas -O1 and above: (unsigned)(float)(unsigned)ceilf(a) loses the ceilf.
//
//   nvcc repro.cu -o repro && ./repro                 FAIL: 0 2 1 (expected 1 3 2)
//   nvcc -Xptxas -O0 repro.cu -o repro && ./repro     PASS
//
// The four conversions become one F2I.U32.TRUNC, which rounds toward zero. rintf and nearbyintf are lost
// the same way. Plain (unsigned)ceilf(a) is correct, and so are int and the 64-bit types.
// Every ptxas tried, 12.3.107 to 13.5.79.
#include <cmath>
#include <cstdio>
#include <cuda_runtime.h>

__global__ void k(const float* in, unsigned* out) {
    unsigned n = (unsigned)ceilf(in[0]);      // 0.25 -> 1
    float f = (float)n;
    out[0] = (unsigned)f;
    out[1] = (unsigned)(float)(unsigned)ceilf(in[1]);   // 2.5 -> 3
    out[2] = (unsigned)(float)(unsigned)rintf(in[2]);   // 1.75 -> 2
}

int main() {
    float h[3] = {0.25f, 2.5f, 1.75f};
    unsigned o[3], want[3] = {1, 3, 2}, *out; float* in;
    cudaMalloc(&in, sizeof h); cudaMalloc(&out, sizeof o);
    cudaMemcpy(in, h, sizeof h, cudaMemcpyHostToDevice);
    k<<<1, 1>>>(in, out);
    if (cudaMemcpy(o, out, sizeof o, cudaMemcpyDeviceToHost) != cudaSuccess) { printf("CUDA error\n"); return 2; }
    printf("%u %u %u, expected %u %u %u\n", o[0], o[1], o[2], want[0], want[1], want[2]);
    bool ok = o[0] == want[0] && o[1] == want[1] && o[2] == want[2];
    printf(ok ? "PASS\n" : "FAIL\n");
    return !ok;
}
