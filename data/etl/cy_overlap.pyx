# cy_overlap.pyx
# cython: boundscheck=False, wraparound=False, initializedcheck=False, cdivision=True, language_level=3
import numpy as np
cimport numpy as np

ctypedef np.uint64_t u64

cdef inline bint overlap_any_mv(const u64[::1] a, const u64[::1] b) nogil:
    cdef Py_ssize_t i, n = a.shape[0]
    for i in range(n):
        if a[i] & b[i]:
            return True
    return False

def all_pairs_overlap_any(list arrs):
    """
    arrs: lista de np.ndarray(np.uint64, 1D), C-contiguous (pueden ser read-only).
    Devuelve lista de pares (i, j) con i<j donde hay solape (AND!=0).
    """
    cdef Py_ssize_t n = len(arrs)
    cdef Py_ssize_t i, j
    cdef list res = []
    cdef np.ndarray[u64, ndim=1] ai_arr, bj_arr
    cdef const u64[::1] ai, bj   # <-- CONST: acepta buffers read-only

    for i in range(n):
        ai_arr = arrs[i]
        ai = ai_arr              # memoryview solo-lectura
        for j in range(i + 1, n):
            bj_arr = arrs[j]
            bj = bj_arr
            if overlap_any_mv(ai, bj):
                res.append((i, j))
    return res
