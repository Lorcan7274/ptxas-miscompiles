// clang++ -x cuda --no-offload-new-driver --cuda-gpu-arch=sm_89 -O2 bfe.cu -o bfe -lcudart && ./bfe    wrong
// add -Xcuda-ptxas -O0, or build with nvcc: correct
#include <cstdio>
#include <cuda_runtime.h>
__global__ void k(const int* x, float* f, int n) { int t = threadIdx.x; if (t < n) f[t] = (float)(unsigned)(int)(signed char)(x[t] >> 8); }
int main() {
    int hx[256], *x; float hf[256], *f; int bad = 0;
    for (int t = 0; t < 256; t++) hx[t] = t << 8;
    cudaMalloc(&x, sizeof hx); cudaMalloc(&f, sizeof hf); cudaMemcpy(x, hx, sizeof hx, cudaMemcpyHostToDevice);
    k<<<1, 256>>>(x, f, 256); cudaMemcpy(hf, f, sizeof hf, cudaMemcpyDeviceToHost);
    for (int t = 0; t < 256; t++) { float w = (float)(unsigned)(int)(signed char)(hx[t] >> 8); if (hf[t] != w && bad++ < 2) printf("byte %02x: got %.1f, expected %.1f\n", t, hf[t], w); }
    printf("%d of 256 wrong\n%s\n", bad, bad ? "FAIL" : "PASS"); return bad != 0;
}
