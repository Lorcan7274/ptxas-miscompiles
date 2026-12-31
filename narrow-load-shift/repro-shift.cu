// nvcc repro-shift.cu -o repro && ./repro                 wrong
// nvcc -Xptxas -O0 repro-shift.cu -o repro && ./repro     correct
#include <cstdio>
#include <cuda_runtime.h>
#define N 1024

// v is either a full 32-bit value or one byte. For a byte, (float)(v >> 16) must be 0.
__global__ void k(const unsigned* x, const unsigned char* b, float* f, int n) {
    int t = blockIdx.x * blockDim.x + threadIdx.x;
    if (t >= n) return;
    unsigned v = (x[t] & 1u) ? x[t] : (unsigned)b[t];
    f[t] = (float)(v >> 16);
}

int main() {
    static unsigned hx[N]; static unsigned char hb[N]; static float rf[N];
    unsigned* x; unsigned char* b; float* f;
    for (int t = 0; t < N; t++) { hx[t] = t * 2654435761u; hb[t] = (unsigned char)(t * 37 + 5); }
    cudaMalloc(&x, sizeof hx); cudaMalloc(&b, sizeof hb); cudaMalloc(&f, sizeof rf);
    cudaMemcpy(x, hx, sizeof hx, cudaMemcpyHostToDevice); cudaMemcpy(b, hb, sizeof hb, cudaMemcpyHostToDevice);
    k<<<N / 256, 256>>>(x, b, f, N);
    cudaMemcpy(rf, f, sizeof rf, cudaMemcpyDeviceToHost);
    int bad = 0;
    for (int t = 0; t < N; t++) {
        unsigned v = (hx[t] & 1u) ? hx[t] : (unsigned)hb[t];
        if (rf[t] != (float)(v >> 16) && bad++ < 3) printf("v = %u: (float)(v >> 16) gave %g, expected %g\n", v, rf[t], (float)(v >> 16));
    }
    printf("(float)(v >> 16): %d of %d wrong\n%s\n", bad, N, bad ? "FAIL" : "PASS");
    return bad != 0;
}
