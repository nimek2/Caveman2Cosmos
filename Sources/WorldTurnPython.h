#pragma once
#include "WorldTurnRpc.h"

// Args and result storage stay alive while synchronous dispatch parks the worker.
// Python side effects, return values and override flags retain their exact order.
namespace WorldTurn
{
template <class Args> struct PythonInvocation : Call
{
	const char *module;
	const char *function;
	const Args *args;
	bool success, inspectDefault, usingDefault;
	PythonInvocation(const char *m, const char *f, const Args *a, bool inspect)
	    : module(m), function(f), args(a), success(false), inspectDefault(inspect), usingDefault(false)
	{
	}
	void execute()
	{
		success =
		    originalDll()->getPythonIFace()->callFunction(module, function, args ? args->makeFunctionArgs() : NULL);
		if (success && inspectDefault)
			usingDefault = originalDll()->getPythonIFace()->pythonUsingDefaultImpl();
	}
};
template <class Args, class Result> struct PythonResultInvocation : PythonInvocation<Args>
{
	Result *result;
	PythonResultInvocation(const char *m, const char *f, const Args *a, Result *r, bool inspect)
	    : PythonInvocation<Args>(m, f, a, inspect), result(r)
	{
	}
	void execute()
	{
		this->success = originalDll()->getPythonIFace()->callFunction(
		    this->module, this->function, this->args ? this->args->makeFunctionArgs() : NULL, result);
		if (this->success && this->inspectDefault)
			this->usingDefault = originalDll()->getPythonIFace()->pythonUsingDefaultImpl();
	}
};
template <class Args>
inline bool pythonInvoke(const char *module, const char *function, const Args *args, bool *usingDefault = NULL)
{
	PythonInvocation<Args> call(module, function, args, usingDefault != NULL);
	dispatch(call, args ? "Python::callWithArgs" : "Python::callWithoutArgs");
	if (usingDefault)
		*usingDefault = call.usingDefault;
	return call.success;
}
template <class Args, class Result>
inline bool pythonInvokeResult(const char *module, const char *function, const Args *args, Result *result,
                               bool *usingDefault = NULL)
{
	PythonResultInvocation<Args, Result> call(module, function, args, result, usingDefault != NULL);
	dispatch(call, args ? "Python::callWithArgs" : "Python::callWithoutArgs");
	if (usingDefault)
		*usingDefault = call.usingDefault;
	return call.success;
}
} // namespace WorldTurn
