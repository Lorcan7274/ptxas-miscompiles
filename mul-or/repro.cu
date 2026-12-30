// ptxas -O1 and above: (a * b) | 3 is one too large when a and b both end in the bits 11.
//
//   nvcc repro.cu -o repro && ./repro                 FAIL: 12, 24, 16 (expected 11, 23, 15)
//   nvcc -Xptxas -O0 repro.cu -o repro && ./repro     PASS
//
// a * b then ends in the bits 01, so "| 3" is the same as "+ 2". ptxas emits IMAD a, b, 0x3: "+ 3".
// Wrong for every x and y. ptxas 13.4.59 to 13.5.79; 13.3.73 and older emit IMAD a, b, 0x2.
#include <cstdio>
#include <cuda_runtime.h>

__global__ void k(const unsigned* in, unsigned* out) {
    unsigned x = in[0], y = in[1];
    out[0] = ((x | 3u) * (y | 3u)) | 3u;
    out[1] = ((4u * x + 3u) * (4u * y + 3u)) | 3u;
    out[2] = ((x | 3u) * (y | 3u) | 3u) + in[2];
}

int main() {
    unsigned h[3] = {0, 1, 4}, o[3], want[3] = {11, 23, 15};
    unsigned *in, *out;
    cudaMalloc(&in, sizeof h); cudaMalloc(&out, sizeof o);
    cudaMemcpy(in, h, sizeof h, cudaMemcpyHostToDevice);
    k<<<1, 1>>>(in, out);
    if (cudaMemcpy(o, out, sizeof o, cudaMemcpyDeviceToHost) != cudaSuccess) { printf("CUDA error\n"); return 2; }
    printf("x = 0, y = 1: %u %u %u, expected %u %u %u\n", o[0], o[1], o[2], want[0], want[1], want[2]);
    bool ok = o[0] == want[0] && o[1] == want[1] && o[2] == want[2];
    printf(ok ? "PASS\n" : "FAIL\n");
    return !ok;
}
