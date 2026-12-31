#include <cstdio>
#include <cuda_runtime.h>
#define N 1024
__host__ __device__ float f(float a, int i) {
    for (int k = 0; k < 4; k++) {
        a = -a;
        if (i >= 0) i = (i & k) - i;
        else a = 0.75f;
    }
    return a;
}
__global__ void kern(const float* a, const int* i, float* out, int n) {
    int t = blockIdx.x * blockDim.x + threadIdx.x;
    if (t < n) out[t] = f(a[t], i[t]);
}
int main() {
    static float ha[N], r[N]; static int hi[N];
    float *a, *out; int* i;
    for (int t = 0; t < N; t++) { ha[t] = 1.5f + t; hi[t] = (t % 5) - 2; }
    cudaMalloc(&a, sizeof ha); cudaMalloc(&i, sizeof hi); cudaMalloc(&out, sizeof r);
    cudaMemcpy(a, ha, sizeof ha, cudaMemcpyHostToDevice); cudaMemcpy(i, hi, sizeof hi, cudaMemcpyHostToDevice);
    kern<<<N / 256, 256>>>(a, i, out, N);
    cudaMemcpy(r, out, sizeof r, cudaMemcpyDeviceToHost);
    int bad = 0;
    for (int t = 0; t < N; t++) if (r[t] != f(ha[t], hi[t]) && bad++ < 2) printf("a = %g, i = %d: got %g, expected %g\n", ha[t], hi[t], r[t], f(ha[t], hi[t]));
    printf("%d of %d wrong\n%s\n", bad, N, bad ? "FAIL" : "PASS");
    return 0;
}
