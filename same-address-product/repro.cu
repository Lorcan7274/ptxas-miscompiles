// nvcc repro.cu -o repro && ./repro                      wrong
// nvcc -Xptxas -O0 repro.cu -o repro && ./repro          correct
// nvcc -Xptxas -fmad=false repro.cu -o repro && ./repro  correct
#include <cstdio>
#include <cuda_runtime.h>
#define N 1024

__host__ __device__ __noinline__ float f(float x) { return x + 1.0f; }

__global__ void k(const float* in, float* out, int n) {
    int t = blockIdx.x * blockDim.x + threadIdx.x;
    if (t >= n) return;
    float a = f(in[t * 2]), b = f(in[t * 2 + 1]);
    out[t] = (a * b < 0.0f) ? 1.0f : 0.0f;
}

int main() {
    static float h[N * 2], r[N];
    float *in, *out;
    for (int t = 0; t < N; t++) { h[t * 2] = (t % 13) - 6.25f; h[t * 2 + 1] = (t % 11) - 5.5f; }
    cudaMalloc(&in, sizeof h); cudaMalloc(&out, sizeof r);
    cudaMemcpy(in, h, sizeof h, cudaMemcpyHostToDevice);
    k<<<N / 256, 256>>>(in, out, N);
    cudaMemcpy(r, out, sizeof r, cudaMemcpyDeviceToHost);
    int bad = 0;
    for (int t = 0; t < N; t++) {
        float a = f(h[t * 2]), b = f(h[t * 2 + 1]), want = (a * b < 0.0f) ? 1.0f : 0.0f;
        if (r[t] != want && bad++ < 3) printf("a = %g, b = %g, a * b = %g: (a * b < 0) gave %g, expected %g\n", a, b, a * b, r[t], want);
    }
    printf("%d of %d wrong\n%s\n", bad, N, bad ? "FAIL" : "PASS");
    return bad != 0;
}
