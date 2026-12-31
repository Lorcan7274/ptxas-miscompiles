// Found by cxxfuzz (seed 9, module 81216, kernel 7). Same PTX, different results:
//   13.5.79 -O3
// against ptxas -O0. Input: 4 floats, 2 ints, 2 unsigned, as bit patterns. "want" is what -O0 gives.
//   nvcc -arch=sm_121 -Xcicc -O2 repro.cu -o repro && ./repro
//   nvcc -arch=sm_121 -Xcicc -O2 -Xptxas -O0 repro.cu -o repro0 && ./repro0
#include <cstdio>

#include <math.h>
#include <string.h>
#define NIN 8
#define NOUT 8
#define DEV static __device__ __forceinline__
#define CK(x) (x)
#define CKD(x) (x)
#define F2I(x) ((int)(x))
#define F2U(x) ((unsigned)(x))
#define D2L(x) ((long long)(x))
#define INEG(x) (-(x))
#define IABS(x) ((x) < 0 ? -(x) : (x))
DEV float bits2f(unsigned u) { return __uint_as_float(u); }
DEV unsigned f2bits(float f) { return __float_as_uint(f); }
#define NOINL static __device__ __noinline__
// functions the compiler has to call
NOINL float hf1(float x) { return CK(x + 1.0f); }
NOINL float hf2(float x, float y) { return CK(CK(x * y) - x); }
NOINL float hfsel(const float* p, unsigned i) { return p[i & 3u]; }
NOINL int hi1(int x) { return (int)((unsigned)x * 3u) ^ 5; }
NOINL unsigned hu2(unsigned a, unsigned b) { return (a | 3u) + (b >> 1); }
NOINL unsigned long long hw1(unsigned long long a) { return (a << 7) ^ (a >> 3); }
NOINL void hput(unsigned* p, unsigned i, unsigned v) { p[i & 15u] = v; }
NOINL void hputf(float* p, unsigned i, float v) { p[i & 3u] = v; }
// a value taken apart and put together through memory
DEV unsigned hi16(unsigned v) { unsigned short h[2]; memcpy(h, &v, 4); return h[1]; }
DEV unsigned lo16(unsigned v) { unsigned short h[2]; memcpy(h, &v, 4); return h[0]; }
DEV int hi16s(int v) { short h[2]; memcpy(h, &v, 4); return h[1]; }
DEV unsigned byteof(unsigned v, unsigned k) { unsigned char b[4]; memcpy(b, &v, 4); return b[k & 3u]; }
DEV int sbyteof(int v, unsigned k) { signed char b[4]; memcpy(b, &v, 4); return b[k & 3u]; }
DEV unsigned hi32(unsigned long long v) { unsigned h[2]; memcpy(h, &v, 8); return h[1]; }
DEV unsigned lo32(unsigned long long v) { unsigned h[2]; memcpy(h, &v, 8); return h[0]; }
DEV unsigned long long join32(unsigned lo, unsigned hi) { unsigned h[2] = {lo, hi}; unsigned long long v; memcpy(&v, h, 8); return v; }
DEV unsigned join16(unsigned lo, unsigned hi) { unsigned short h[2] = {(unsigned short)lo, (unsigned short)hi}; unsigned v; memcpy(&v, h, 4); return v; }

__device__ void body0(const unsigned* in, unsigned* out) {
    float f0 = CK(bits2f(in[0])), f1 = CK(bits2f(in[1])), f2 = CK(bits2f(in[2])), f3 = CK(bits2f(in[3]));
    int i0 = (int)in[4], i1 = (int)in[5]; unsigned u0 = in[6], u1 = in[7];
    long long lt7 = ((long long)((unsigned long long)((long long)(i1)) << ((int)(u0) & 63)) >> ((int)((((((unsigned)(short)(1000u) * 31u)) & 31u) == 31u ? hi32((unsigned long long)(0xffffu)) : (u1 << (u0 & 31u)))) & 63));
    unsigned long long wt8 = (unsigned long long)((u0 / (((((((u1 | 5u) * 63u) | 5u) & 31u) * (hi32((unsigned long long)(u0)) & 5u) + (((unsigned)(((unsigned long long)((0u << 3)) * (unsigned long long)((u1 | 31u))) >> 32) & 5u) * 8u + 63u)) & 5u) | 1u)));
    if ((CK(fminf(f0, CK(fminf(7.0f, f2)))) <= CK(hf1(f0) + CK(f1 + f2)))) {
        long long lt13 = (lt7 / ((long long)(3 & 0xffff) + 1));
        if (((long long)((unsigned long long)(lt7) - (unsigned long long)((long long)(i0))) == ((long long)(i1) & (long long)(i1)))) {
            if (((CK((float)(u1)) < ((32 == i0) ? f2 : f3)) && (f0 == CK(f0 - 100.0f)))) {
                u1 = u1;
            }
            u0 = F2U(CK(-(CK(CK(rintf(f3)) - CK((float)(i1))))));
            long long lt14 = lt13;
        }
        wt8 = join32(((((((double)(0.5f) == (double)(f1)) ? u0 : u1) & 63u) + ((((u0 << 16) * u1)) >= 5u ? u1 : (unsigned)(unsigned char)(u1))) >> 1), (unsigned)(((i0 < i0) ? wt8 : wt8)));
    }
    u1 = ((unsigned)(((long long)(int)((unsigned)(signed char)(hi32(wt8))) * (long long)(int)((unsigned)(signed char)(((i0 < i1) ? 0u : u0)))) >> 32) + 31u);
    out[0] = f2bits(f0); out[1] = f2bits(f1); out[2] = f2bits(f2); out[3] = f2bits(f3);
    out[4] = (unsigned)i0; out[5] = (unsigned)i1; out[6] = u0; out[7] = u1;
}
__global__ void k(const unsigned* in, unsigned* out) { body0(in, out); }

int main() {
    unsigned in[8] = {0x447a0000, 0x3c67db99, 0x4113efd9, 0x40a00000, 0x000001e5, 0x0000000f, 0x21c71782, 0x80000000};
    unsigned want[8] = {0x447a0000, 0x3c67db99, 0x4113efd9, 0x40a00000, 0x000001e5, 0x0000000f, 0x21c71782, 0x0000001e};
    unsigned got[8], *din, *dout;
    cudaMalloc(&din, sizeof in); cudaMalloc(&dout, sizeof got);
    cudaMemcpy(din, in, sizeof in, cudaMemcpyHostToDevice);
    k<<<1, 1>>>(din, dout);
    cudaError_t e = cudaGetLastError();
    if (e == cudaSuccess) e = cudaMemcpy(got, dout, sizeof got, cudaMemcpyDeviceToHost);
    if (e != cudaSuccess) { printf("CUDA error: %s\n", cudaGetErrorString(e)); return 2; }
    int bad = 0;
    for (int i = 0; i < 8; i++) {
        printf("out[%d] = %08x  want %08x%s\n", i, got[i], want[i], got[i] == want[i] ? "" : "  <-- differs");
        bad += got[i] != want[i];
    }
    printf("%s\n", bad ? "FAIL" : "PASS");
    return bad != 0;
}
