// nvcc fold-tie.cu -o repro && ./repro                 wrong
// nvcc -Xptxas -O0 fold-tie.cu -o repro && ./repro     correct
#include <cstdio>
#include <cstring>
#include <cmath>
#include <cuda_runtime.h>

// 4295903232 - 32000 = 4295871232 lies exactly between two floats; round-to-nearest-even gives 4295871488 (4f8006e6).
__global__ void k(float* out, const float* in) {
    out[0] = rintf(4295903232.0f) - 32000.0f;     // constants: computed by ptxas
    out[1] = rintf(in[0]) - in[1];                // the same values at run time
}

int main() {
    float hin[2] = {4295903232.0f, 32000.0f}, h[2], *din, *dout;
    cudaMalloc(&din, sizeof hin); cudaMalloc(&dout, sizeof h);
    cudaMemcpy(din, hin, sizeof hin, cudaMemcpyHostToDevice);
    k<<<1, 1>>>(dout, din);
    cudaMemcpy(h, dout, sizeof h, cudaMemcpyDeviceToHost);
    unsigned b[2]; memcpy(b, h, sizeof b);
    printf("rintf(4295903232.0f) - 32000.0f on constants = %08x  expected 4f8006e6\n", b[0]);
    printf("the same values loaded                      = %08x  expected 4f8006e6\n", b[1]);
    int bad = b[0] != 0x4f8006e6u || b[1] != 0x4f8006e6u;
    puts(bad ? "FAIL" : "PASS");
    return bad;
}
