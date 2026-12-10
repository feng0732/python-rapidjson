/* Probe: expose Boost.JSON's Ryu d2d shortest decimal (mantissa, exponent). */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <cstdint>
#include <cstring>

#include <boost/json/detail/ryu/impl/d2s.ipp>

static PyObject *
probe_d2d(PyObject *self, PyObject *args)
{
    double d;
    if (!PyArg_ParseTuple(args, "d", &d))
        return NULL;
    std::uint64_t bits = 0;
    std::memcpy(&bits, &d, sizeof(d));
    bool sign = (bits >> 63) & 1;
    std::uint64_t mant = bits & ((1ull << 52) - 1);
    std::uint32_t exp = (std::uint32_t)((bits >> 52) & 0x7ff);
    if (exp == 0x7ff) {
        return Py_BuildValue("(iiKi)", 2, sign ? 1 : 0, (unsigned long long)mant, (int)exp);
    }
    if (exp == 0 && mant == 0) {
        return Py_BuildValue("(iiKi)", 1, sign ? 1 : 0, 0ULL, 0);
    }
    auto fd = boost::json::detail::ryu::detail::d2d(mant, exp);
    return Py_BuildValue("(iiKi)", 0, sign ? 1 : 0,
                         (unsigned long long)fd.mantissa, (int)fd.exponent);
}

static PyMethodDef probe_methods[] = {
    {"d2d", probe_d2d, METH_VARARGS, NULL},
    {NULL, NULL, 0, NULL}
};

static struct PyModuleDef probe_module = {
    PyModuleDef_HEAD_INIT, "ryuprobe", NULL, -1, probe_methods
};

PyMODINIT_FUNC PyInit_ryuprobe(void) {
    return PyModule_Create(&probe_module);
}
