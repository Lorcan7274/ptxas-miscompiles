// nvcc repro-memory.cu -o repro && ./repro                      wrong
// nvcc -Xptxas -O0 repro-memory.cu -o repro && ./repro          correct
// nvcc --fmad=false repro-memory.cu -o repro && ./repro         correct
#include <cstdio>
#include <cmath>
#include <cuda_runtime.h>
#define N 1024

// No function calls. p and q are the same buffer, so the write changes what the second read sees.
__global__ void k(float* p, float* q, const float* b, float* neg, float* mag, int n) {
    int t = blockIdx.x * blockDim.x + threadIdx.x;
    if (t >= n) return;
    float x = p[t];
    q[t] = b[t];
    float y = p[t];
    neg[t] = (x * y < 0.0f) ? 1.0f : 0.0f;
    mag[t] = fabsf(x * y);
}

int main() {
    static float ha[N], hb[N], r1[N], r2[N];
    float *p, *b, *o1, *o2;
    for (int t = 0; t < N; t++) { ha[t] = (t % 13) - 5.25f; hb[t] = (t % 11) - 4.5f; }
    cudaMalloc(&p, sizeof ha); cudaMalloc(&b, sizeof hb); cudaMalloc(&o1, sizeof r1); cudaMalloc(&o2, sizeof r2);
    cudaMemcpy(p, ha, sizeof ha, cudaMemcpyHostToDevice); cudaMemcpy(b, hb, sizeof hb, cudaMemcpyHostToDevice);
    k<<<N / 256, 256>>>(p, p, b, o1, o2, N);
    cudaMemcpy(r1, o1, sizeof r1, cudaMemcpyDeviceToHost); cudaMemcpy(r2, o2, sizeof r2, cudaMemcpyDeviceToHost);
    int bad1 = 0, bad2 = 0;
    for (int t = 0; t < N; t++) {
        float x = ha[t], y = hb[t], want1 = (x * y < 0.0f) ? 1.0f : 0.0f, want2 = fabsf(x * y);
        if (r1[t] != want1 && bad1++ < 2) printf("x = %g, y = %g, x * y = %g: (x * y < 0) gave %g, expected %g\n", x, y, x * y, r1[t], want1);
        if (r2[t] != want2 && bad2++ < 2) printf("x = %g, y = %g: fabsf(x * y) gave %g, expected %g\n", x, y, r2[t], want2);
    }
    printf("x * y < 0: %d of %d wrong\nfabsf(x * y): %d of %d wrong\n%s\n", bad1, N, bad2, N, bad1 || bad2 ? "FAIL" : "PASS");
    return bad1 || bad2;
}
