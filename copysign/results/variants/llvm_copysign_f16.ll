target triple = "nvptx64-nvidia-cuda"
define ptx_kernel void @k(ptr addrspace(1) %in, ptr addrspace(1) %out) {
entry:
  %p1 = getelementptr half, ptr addrspace(1) %in, i64 1
  %s = load half, ptr addrspace(1) %in
  %m = load half, ptr addrspace(1) %p1
  %c = call half @llvm.copysign.f16(half %m, half %s)
  %b = bitcast half %c to i16
  %z = icmp eq i16 %b, 0
  %r = select i1 %z, half 0xH7C00, half %c
  %rb = bitcast half %r to i16
  br i1 %z, label %done, label %inc
inc:
  %r1 = add i16 %rb, 1
  br label %done
done:
  %o = phi i16 [ %rb, %entry ], [ %r1, %inc ]
  store i16 %o, ptr addrspace(1) %out
  ret void
}
