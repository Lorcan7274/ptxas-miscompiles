// Plain CUDA C++ that ptxas miscompiles at -O1 and above (12.2 to 13.5).
//   nvcc -O3 -arch=sm_89 repro.cu -o repro && ./repro                  -> wrong
//   nvcc -O3 -arch=sm_89 -Xptxas -O0 repro.cu -o repro && ./repro      -> correct
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cmath>

// out[i] = 1.0f if c is +0.0, else c; and out[n+i] = c + 1 when c is not +0.0
__global__ void k(const float* x, const float* y, float* out, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    float c = copysignf(x[i], y[i]);
    bool z = __float_as_int(c) == 0;    // is c exactly +0.0?
    float r = z ? 1.0f : c;
    out[i] = r;
    if (!z) out[n + i] = r + 1.0f;
}

static uint32_t bits(float f) { uint32_t u; memcpy(&u, &f, 4); return u; }

int main() {
    const int n = 8;
    float x[n] = {0.0f, -0.0f, 1.0f, -2.5f, 3.0e-40f, 1e30f, INFINITY, 0.0f};
    float y[n] = {1.0f, -1.0f, -3.0f, 4.0f, -1.0f, 0.0f, -0.0f, -0.0f};
    float out[2 * n], *dx, *dy, *dout;
    for (int i = 0; i < 2 * n; i++) out[i] = 7.0f;
    cudaMalloc(&dx, sizeof x); cudaMalloc(&dy, sizeof y); cudaMalloc(&dout, sizeof out);
    cudaMemcpy(dx, x, sizeof x, cudaMemcpyHostToDevice);
    cudaMemcpy(dy, y, sizeof y, cudaMemcpyHostToDevice);
    cudaMemcpy(dout, out, sizeof out, cudaMemcpyHostToDevice);
    k<<<1, 32>>>(dx, dy, dout, n);
    cudaError_t e = cudaDeviceSynchronize();
    if (e != cudaSuccess) { printf("CUDA error: %s\n", cudaGetErrorString(e)); return 2; }
    cudaMemcpy(out, dout, sizeof out, cudaMemcpyDeviceToHost);

    int bad = 0;
    for (int i = 0; i < n; i++) {
        float c = copysignf(x[i], y[i]);
        bool z = bits(c) == 0;
        float want0 = z ? 1.0f : c, want1 = z ? 7.0f : c + 1.0f;
        bool ok = bits(out[i]) == bits(want0) && bits(out[n + i]) == bits(want1);
        bad += !ok;
        printf("i=%d x=%-8g y=%-5g  out=%-8g %-8g  expected %-8g %-8g  %s\n",
               i, x[i], y[i], out[i], out[n + i], want0, want1, ok ? "ok" : "WRONG");
    }
    printf("%s: %d of %d wrong\n", bad ? "FAIL" : "PASS", bad, n);
    return bad ? 1 : 0;
}
