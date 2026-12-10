/* Probe: compare PyFloat_Type.tp_repr path vs direct PyOS_double_to_string,
   writing into a caller-provided buffer-like sink. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <pystrtod.h>
#include <string.h>

static PyObject *
probe_repr(PyObject *self, PyObject *args)
{
    PyObject *obj;
    if (!PyArg_ParseTuple(args, "O", &obj))
        return NULL;
    PyObject *s = PyFloat_Type.tp_repr(obj);
    if (s == NULL)
        return NULL;
    Py_ssize_t l;
    const char *p = PyUnicode_AsUTF8AndSize(s, &l);
    if (p == NULL) { Py_DECREF(s); return NULL; }
    PyObject *r = PyBytes_FromStringAndSize(p, l);
    Py_DECREF(s);
    return r;
}

static PyObject *
probe_direct(PyObject *self, PyObject *args)
{
    double d;
    if (!PyArg_ParseTuple(args, "d", &d))
        return NULL;
    char *buf = PyOS_double_to_string(d, 'r', 0, Py_DTSF_ADD_DOT_0, NULL);
    if (buf == NULL)
        return PyErr_NoMemory();
    PyObject *r = PyBytes_FromStringAndSize(buf, strlen(buf));
    PyMem_Free(buf);
    return r;
}

/* Format directly into a fixed stack-ish buffer and return bytes (mimics the
   planned in-C++ fast path feeding RawValue). */
static PyObject *
probe_direct_buf(PyObject *self, PyObject *args)
{
    double d;
    if (!PyArg_ParseTuple(args, "d", &d))
        return NULL;
    char *buf = PyOS_double_to_string(d, 'r', 0, Py_DTSF_ADD_DOT_0, NULL);
    if (buf == NULL)
        return PyErr_NoMemory();
    size_t l = strlen(buf);
    /* copy into a local 64-byte area as RawValue would consume it */
    char local[64];
    memcpy(local, buf, l + 1);
    PyMem_Free(buf);
    return PyBytes_FromStringAndSize(local, (Py_ssize_t)l);
}

static PyMethodDef probe_methods[] = {
    {"repr_path", probe_repr, METH_VARARGS, NULL},
    {"direct_path", probe_direct, METH_VARARGS, NULL},
    {"direct_buf", probe_direct_buf, METH_VARARGS, NULL},
    {NULL, NULL, 0, NULL}
};

static struct PyModuleDef probe_module = {
    PyModuleDef_HEAD_INIT, "fmtprobe", NULL, -1, probe_methods
};

PyMODINIT_FUNC PyInit_fmtprobe(void) {
    return PyModule_Create(&probe_module);
}
