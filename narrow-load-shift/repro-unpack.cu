// nvcc repro-unpack.cu -o repro && ./repro               wrong
// nvcc -Xptxas -O0 repro-unpack.cu -o repro && ./repro   correct
#include <cstdio>
#include <cstring>
#include <cuda_runtime.h>
#define N 1024
#define FORMS(X) \
 X(0, "v = c[j]; high half by memcpy",                 { int v = c[j]; short h[2]; memcpy(h, &v, 4); r = h[1]; }) \
 X(1, "v = cond ? c[j] : a; high half by memcpy",      { int v = (b != 3) ? (int)c[j] : a; short h[2]; memcpy(h, &v, 4); r = h[1]; }) \
 X(2, "v from a loop; high half by memcpy",            { int v = 0; for (int k = (b & 3) + 1; k > 0; k--) v = (j != k) ? (int)c[j] : a; short h[2]; memcpy(h, &v, 4); r = h[1]; }) \
 X(3, "v = c[j]; high half by union",                  { union { int i; short h[2]; } u; u.i = c[j]; r = u.h[1]; }) \
 X(4, "v = c[j]; high half by pointer cast",           { int v = c[j]; r = ((const short*)&v)[1]; }) \
 X(5, "v = c[j]; high half by shift (for comparison)", { int v = c[j]; r = (short)(v >> 16); }) \
 X(6, "v = c[j]; low half by memcpy (for comparison)", { int v = c[j]; short h[2]; memcpy(h, &v, 4); r = h[0]; })
#define NF 7

__host__ __device__ int one(int w, const int* in) {
    int a = in[0], b = in[1], j = in[2] & 7, r = 0; const signed char* c = (const signed char*)(in + 4);
#define X(n, name, code) if (w == n) code
    FORMS(X)
#undef X
    return r;
}
#define X(n, name, code) __global__ void k##n(const int* in8, int* out, int cnt) { \
    int t = blockIdx.x * blockDim.x + threadIdx.x; if (t >= cnt) return; const int* in = in8 + t * 8; \
    int a = in[0], b = in[1], j = in[2] & 7, r = 0; const signed char* c = (const signed char*)(in + 4); code out[t] = r; }
FORMS(X)
#undef X

int main() {
    static int h[N * 8], r[N]; int *in, *out, total = 0; unsigned s = 12345u;
    for (int i = 0; i < N * 8; i++) { s = s * 1664525u + 1013904223u; h[i] = (i % 8 == 1 || i % 8 == 2) ? (int)(s >> 29) : (int)s; }
    cudaMalloc(&in, sizeof h); cudaMalloc(&out, sizeof r); cudaMemcpy(in, h, sizeof h, cudaMemcpyHostToDevice);
    const char* names[NF] = {
#define X(n, name, code) name,
        FORMS(X)
#undef X
    };
    for (int w = 0; w < NF; w++) {
#define X(n, name, code) if (w == n) k##n<<<N / 256, 256>>>(in, out, N);
        FORMS(X)
#undef X
        cudaMemcpy(r, out, sizeof r, cudaMemcpyDeviceToHost); int bad = 0, ex = -1;
        for (int t = 0; t < N; t++) if (r[t] != one(w, h + t * 8)) { bad++; if (ex < 0) ex = t; }
        printf("%-48s %4d of %d wrong", names[w], bad, N); if (ex >= 0) printf("   e.g. got %d, expected %d", r[ex], one(w, h + ex * 8)); printf("\n"); total += bad;
    }
    printf("%s\n", total ? "FAIL" : "PASS"); return total != 0;
}
