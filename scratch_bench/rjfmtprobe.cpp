/* Probe: format doubles with vendored RapidJSON internal::dtoa and expose
   the raw buffer plus parsed (digits, exponent) for differential analysis. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "rapidjson/internal/dtoa.h"
#include "rapidjson/rapidjson.h"

static PyObject *
probe_rjdtoa(PyObject *self, PyObject *args)
{
    double d;
    if (!PyArg_ParseTuple(args, "d", &d))
        return NULL;
    char buffer[64];
    char *end = rapidjson::internal::dtoa(d, buffer, 324);
    return PyBytes_FromStringAndSize(buffer, (Py_ssize_t)(end - buffer));
}

/* Expose Grisu2 raw digits + K for analysis */
static PyObject *
probe_grisu(PyObject *self, PyObject *args)
{
    double d;
    if (!PyArg_ParseTuple(args, "d", &d))
        return NULL;
    char buffer[64];
    int length = 0, K = 0;
    rapidjson::internal::Grisu2(d, buffer, &length, &K);
    return Py_BuildValue("(s#i)", buffer, (Py_ssize_t)length, K);
}

static PyMethodDef probe_methods[] = {
    {"rjdtoa", probe_rjdtoa, METH_VARARGS, NULL},
    {"grisu", probe_grisu, METH_VARARGS, NULL},
    {NULL, NULL, 0, NULL}
};

static struct PyModuleDef probe_module = {
    PyModuleDef_HEAD_INIT, "rjfmtprobe", NULL, -1, probe_methods
};

PyMODINIT_FUNC PyInit_rjfmtprobe(void) {
    return PyModule_Create(&probe_module);
}
