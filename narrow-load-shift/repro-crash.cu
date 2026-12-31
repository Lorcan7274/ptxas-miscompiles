// nvcc repro-crash.cu -o repro && ./repro                 illegal address
// nvcc -Xptxas -O0 repro-crash.cu -o repro && ./repro     correct
#include <cstdio>
#include <cstring>
#include <cuda_runtime.h>
#define N 1024

__device__ __host__ unsigned hi16(unsigned v) { unsigned short h[2]; memcpy(h, &v, 4); return h[1]; }

// The high half of a byte is 0, so i is always 4.
__device__ __host__ unsigned f(const unsigned* in) {
    unsigned a[16], s = in[6], i = in[7];
    for (int q = 0; q < 16; q++) a[q] = in[q & 7] + (unsigned)q;
    for (int k = 0; k < (int)(in[5] & 15) + 5; k++) {
        i = 4u - hi16(((const unsigned char*)in)[k & 31]);
        s ^= a[i & 15u];
    }
    return s + i;
}
__global__ void k(const unsigned* in, unsigned* out) {
    int t = blockIdx.x * blockDim.x + threadIdx.x;
    out[t] = f(in + t * 8);
}

int main() {
    static unsigned hin[N * 8], ho[N]; unsigned *in, *o;
    for (int i = 0; i < N * 8; i++) hin[i] = i * 2654435761u;
    cudaMalloc(&in, sizeof hin); cudaMalloc(&o, sizeof ho);
    cudaMemcpy(in, hin, sizeof hin, cudaMemcpyHostToDevice);
    k<<<N / 256, 256>>>(in, o);
    cudaError_t e = cudaDeviceSynchronize();
    if (e != cudaSuccess) { printf("CUDA error: %s\nFAIL\n", cudaGetErrorString(e)); return 2; }
    cudaMemcpy(ho, o, sizeof ho, cudaMemcpyDeviceToHost);
    int bad = 0;
    for (int t = 0; t < N; t++) bad += ho[t] != f(hin + t * 8);
    printf("%d of %d wrong\n%s\n", bad, N, bad ? "FAIL" : "PASS");
    return bad != 0;
}
