target triple = "nvptx64-nvidia-cuda"
define ptx_kernel void @k(ptr addrspace(1) %in, ptr addrspace(1) %out) {
entry:
  %p1 = getelementptr double, ptr addrspace(1) %in, i64 1
  %s = load double, ptr addrspace(1) %in
  %m = load double, ptr addrspace(1) %p1
  %c = call double @llvm.copysign.f64(double %m, double %s)
  %b = bitcast double %c to i64
  %z = icmp eq i64 %b, 0
  %r = select i1 %z, double 0x7FF0000000000000, double %c
  %rb = bitcast double %r to i64
  br i1 %z, label %done, label %inc
inc:
  %r1 = add i64 %rb, 1
  br label %done
done:
  %o = phi i64 [ %rb, %entry ], [ %r1, %inc ]
  store i64 %o, ptr addrspace(1) %out
  ret void
}
