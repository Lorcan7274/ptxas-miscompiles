// clang++ -x cuda --no-offload-new-driver --cuda-gpu-arch=sm_89 -O2 abs.cu -o abs -lcudart && ./abs    wrong
// add -Xcuda-ptxas -O0, or build with nvcc: correct
#include <cstdio>
#include <cstdlib>
#include <cuda_runtime.h>
__global__ void k(const short* x, float* f, int* g, int n) { int t = threadIdx.x; if (t < n) { f[t] = (float)abs((int)x[t]); g[t] = abs((int)x[t]); } }
int main() {
    short hx[4] = {-32768, -32767, -1, 5}, *x; float hf[4], *f; int hg[4], *g, bad = 0;
    cudaMalloc(&x, sizeof hx); cudaMalloc(&f, sizeof hf); cudaMalloc(&g, sizeof hg); cudaMemcpy(x, hx, sizeof hx, cudaMemcpyHostToDevice);
    k<<<1, 4>>>(x, f, g, 4); cudaMemcpy(hf, f, sizeof hf, cudaMemcpyDeviceToHost); cudaMemcpy(hg, g, sizeof hg, cudaMemcpyDeviceToHost);
    for (int t = 0; t < 4; t++) { int w = abs((int)hx[t]); bad += hf[t] != (float)w || hg[t] != w; printf("abs(%d): float %.1f, int %d, expected %d\n", hx[t], hf[t], hg[t], w); }
    puts(bad ? "FAIL" : "PASS"); return bad != 0;
}
