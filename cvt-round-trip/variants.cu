#include <cstdio>
#include <cmath>
#include <cuda_runtime.h>
#define N 2048
__host__ __device__ unsigned f(int w, unsigned x, unsigned y) {
  float a = (x % 2000001u) * 0.001f, b = (y % 1000u) * 0.01f, c = a - 1000.0f; double d = (x % 2000001u) * 0.001;   // a, d in [0, 2000], c in [-1000, 1000]
  switch (w) {
    case 0: return (unsigned)(unsigned)(float)(unsigned)ceilf(a);
    case 1: return (unsigned)(int)(float)(int)ceilf(a);
    case 2: return (unsigned)(unsigned long long)(float)(unsigned long long)ceilf(a);
    case 3: return (unsigned)(long long)(float)(long long)ceilf(a);
    case 4: return (unsigned)(unsigned short)(float)(unsigned short)ceilf(a);
    case 5: return (unsigned)(unsigned char)(float)(unsigned char)ceilf(a);
    case 6: return (unsigned)(unsigned)(float)(unsigned)floorf(a);
    case 7: return (unsigned)(int)(float)(int)floorf(a);
    case 8: return (unsigned)(unsigned long long)(float)(unsigned long long)floorf(a);
    case 9: return (unsigned)(long long)(float)(long long)floorf(a);
    case 10: return (unsigned)(unsigned short)(float)(unsigned short)floorf(a);
    case 11: return (unsigned)(unsigned char)(float)(unsigned char)floorf(a);
    case 12: return (unsigned)(unsigned)(float)(unsigned)rintf(a);
    case 13: return (unsigned)(int)(float)(int)rintf(a);
    case 14: return (unsigned)(unsigned long long)(float)(unsigned long long)rintf(a);
    case 15: return (unsigned)(long long)(float)(long long)rintf(a);
    case 16: return (unsigned)(unsigned short)(float)(unsigned short)rintf(a);
    case 17: return (unsigned)(unsigned char)(float)(unsigned char)rintf(a);
    case 18: return (unsigned)(unsigned)(float)(unsigned)nearbyintf(a);
    case 19: return (unsigned)(int)(float)(int)nearbyintf(a);
    case 20: return (unsigned)(unsigned long long)(float)(unsigned long long)nearbyintf(a);
    case 21: return (unsigned)(long long)(float)(long long)nearbyintf(a);
    case 22: return (unsigned)(unsigned short)(float)(unsigned short)nearbyintf(a);
    case 23: return (unsigned)(unsigned char)(float)(unsigned char)nearbyintf(a);
    case 24: return (unsigned)(unsigned)(float)(unsigned)roundf(a);
    case 25: return (unsigned)(int)(float)(int)roundf(a);
    case 26: return (unsigned)(unsigned long long)(float)(unsigned long long)roundf(a);
    case 27: return (unsigned)(long long)(float)(long long)roundf(a);
    case 28: return (unsigned)(unsigned short)(float)(unsigned short)roundf(a);
    case 29: return (unsigned)(unsigned char)(float)(unsigned char)roundf(a);
    case 30: return (unsigned)(unsigned)(float)(unsigned)truncf(a);
    case 31: return (unsigned)(int)(float)(int)truncf(a);
    case 32: return (unsigned)(unsigned long long)(float)(unsigned long long)truncf(a);
    case 33: return (unsigned)(long long)(float)(long long)truncf(a);
    case 34: return (unsigned)(unsigned short)(float)(unsigned short)truncf(a);
    case 35: return (unsigned)(unsigned char)(float)(unsigned char)truncf(a);
    case 36: return (unsigned)(unsigned)(double)(unsigned)ceil(d);
    case 37: return (unsigned)(int)(double)(int)ceil(d);
    case 38: return (unsigned)(unsigned long long)(double)(unsigned long long)ceil(d);
    case 39: return (unsigned)(long long)(double)(long long)ceil(d);
    case 40: return (unsigned)(unsigned)(double)(unsigned)floor(d);
    case 41: return (unsigned)(int)(double)(int)floor(d);
    case 42: return (unsigned)(unsigned long long)(double)(unsigned long long)floor(d);
    case 43: return (unsigned)(long long)(double)(long long)floor(d);
    case 44: return (unsigned)(unsigned)(double)(unsigned)rint(d);
    case 45: return (unsigned)(int)(double)(int)rint(d);
    case 46: return (unsigned)(unsigned long long)(double)(unsigned long long)rint(d);
    case 47: return (unsigned)(long long)(double)(long long)rint(d);
    case 48: return (unsigned)(float)(unsigned)ceilf(a);
    case 49: return (unsigned)(double)(unsigned)ceilf(a);
    case 50: return (unsigned)(int)(float)(unsigned)ceilf(a);
    case 51: return (unsigned)(float)(int)ceilf(a);
    case 52: return (unsigned)(unsigned)(float)(int)ceilf(a);
    case 53: return (unsigned)((float)(unsigned)ceilf(a) * 1.0f);
    case 54: return (unsigned)((float)(unsigned)ceilf(a) + b);
    case 55: return (unsigned)(float)((unsigned)ceilf(a) + 1u);
    case 56: return (unsigned)(float)(unsigned)(ceilf(a) + b);
    case 57: return (unsigned)(float)(unsigned)ceilf(a * b);
    case 58: return (unsigned)(float)(unsigned)(a + 0.5f);
    case 59: return (unsigned)(float)(unsigned)ceilf(fabsf(c));
    case 60: return (unsigned)(float)(unsigned)-floorf(-a);
    case 61: return (unsigned)sqrtf((float)(unsigned)ceilf(a));
    case 62: return (unsigned)(float)(unsigned)(float)(unsigned)ceilf(a);
    case 63: return (unsigned)(float)(int)(float)(unsigned)ceilf(a);
  } return 0; }
__global__ void k(const unsigned* in, unsigned* out, int w) { int t = blockIdx.x * blockDim.x + threadIdx.x; if (t < N) out[t] = f(w, in[t], in[(t + 1) % N]); }
int main() {
  static unsigned h[N], o[N]; unsigned s = 12345; for (int i = 0; i < N; i++) { s = s * 1664525u + 1013904223u; h[i] = i < 64 ? i * 250 : s; }
  unsigned *in, *out; cudaMalloc(&in, sizeof h); cudaMalloc(&out, sizeof h); cudaMemcpy(in, h, sizeof h, cudaMemcpyHostToDevice);
  const char* names[] = {"(unsigned)(unsigned)(float)(unsigned)ceilf(a)","(unsigned)(int)(float)(int)ceilf(a)","(unsigned)(unsigned long long)(float)(unsigned long long)ceilf(a)","(unsigned)(long long)(float)(long long)ceilf(a)","(unsigned)(unsigned short)(float)(unsigned short)ceilf(a)","(unsigned)(unsigned char)(float)(unsigned char)ceilf(a)","(unsigned)(unsigned)(float)(unsigned)floorf(a)","(unsigned)(int)(float)(int)floorf(a)","(unsigned)(unsigned long long)(float)(unsigned long long)floorf(a)","(unsigned)(long long)(float)(long long)floorf(a)","(unsigned)(unsigned short)(float)(unsigned short)floorf(a)","(unsigned)(unsigned char)(float)(unsigned char)floorf(a)","(unsigned)(unsigned)(float)(unsigned)rintf(a)","(unsigned)(int)(float)(int)rintf(a)","(unsigned)(unsigned long long)(float)(unsigned long long)rintf(a)","(unsigned)(long long)(float)(long long)rintf(a)","(unsigned)(unsigned short)(float)(unsigned short)rintf(a)","(unsigned)(unsigned char)(float)(unsigned char)rintf(a)","(unsigned)(unsigned)(float)(unsigned)nearbyintf(a)","(unsigned)(int)(float)(int)nearbyintf(a)","(unsigned)(unsigned long long)(float)(unsigned long long)nearbyintf(a)","(unsigned)(long long)(float)(long long)nearbyintf(a)","(unsigned)(unsigned short)(float)(unsigned short)nearbyintf(a)","(unsigned)(unsigned char)(float)(unsigned char)nearbyintf(a)","(unsigned)(unsigned)(float)(unsigned)roundf(a)","(unsigned)(int)(float)(int)roundf(a)","(unsigned)(unsigned long long)(float)(unsigned long long)roundf(a)","(unsigned)(long long)(float)(long long)roundf(a)","(unsigned)(unsigned short)(float)(unsigned short)roundf(a)","(unsigned)(unsigned char)(float)(unsigned char)roundf(a)","(unsigned)(unsigned)(float)(unsigned)truncf(a)","(unsigned)(int)(float)(int)truncf(a)","(unsigned)(unsigned long long)(float)(unsigned long long)truncf(a)","(unsigned)(long long)(float)(long long)truncf(a)","(unsigned)(unsigned short)(float)(unsigned short)truncf(a)","(unsigned)(unsigned char)(float)(unsigned char)truncf(a)","(unsigned)(unsigned)(double)(unsigned)ceil(d)","(unsigned)(int)(double)(int)ceil(d)","(unsigned)(unsigned long long)(double)(unsigned long long)ceil(d)","(unsigned)(long long)(double)(long long)ceil(d)","(unsigned)(unsigned)(double)(unsigned)floor(d)","(unsigned)(int)(double)(int)floor(d)","(unsigned)(unsigned long long)(double)(unsigned long long)floor(d)","(unsigned)(long long)(double)(long long)floor(d)","(unsigned)(unsigned)(double)(unsigned)rint(d)","(unsigned)(int)(double)(int)rint(d)","(unsigned)(unsigned long long)(double)(unsigned long long)rint(d)","(unsigned)(long long)(double)(long long)rint(d)","(unsigned)(float)(unsigned)ceilf(a)","(unsigned)(double)(unsigned)ceilf(a)","(unsigned)(int)(float)(unsigned)ceilf(a)","(unsigned)(float)(int)ceilf(a)","(unsigned)(unsigned)(float)(int)ceilf(a)","(unsigned)((float)(unsigned)ceilf(a) * 1.0f)","(unsigned)((float)(unsigned)ceilf(a) + b)","(unsigned)(float)((unsigned)ceilf(a) + 1u)","(unsigned)(float)(unsigned)(ceilf(a) + b)","(unsigned)(float)(unsigned)ceilf(a * b)","(unsigned)(float)(unsigned)(a + 0.5f)","(unsigned)(float)(unsigned)ceilf(fabsf(c))","(unsigned)(float)(unsigned)-floorf(-a)","(unsigned)sqrtf((float)(unsigned)ceilf(a))","(unsigned)(float)(unsigned)(float)(unsigned)ceilf(a)","(unsigned)(float)(int)(float)(unsigned)ceilf(a)"}; int nbad = 0;
  for (int w = 0; w < 64; w++) {
    k<<<N / 256, 256>>>(in, out, w); cudaMemcpy(o, out, sizeof h, cudaMemcpyDeviceToHost); int bad = 0, first = -1;
    for (int i = 0; i < N; i++) if (o[i] != f(w, h[i], h[(i + 1) % N])) { if (first < 0) first = i; bad++; }
    if (bad) { nbad++; printf("%-52s %4d of %d wrong   a=%g: got %u, expected %u\n", names[w], bad, N, (h[first] % 2000001u) * 0.001f, o[first], f(w, h[first], h[(first + 1) % N])); }
  } printf("%d of 64 forms wrong\n", nbad); }
