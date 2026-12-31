__global__ void k(const unsigned* in, unsigned* out) {
    unsigned u0 = in[0], u1 = in[1];
    for (int i = 0; i < 1; i++) u0 = 1u - ((unsigned)(((long long)(int)u1 * (long long)(int)u0) >> 32) << 2);
    out[0] = u0;
}
