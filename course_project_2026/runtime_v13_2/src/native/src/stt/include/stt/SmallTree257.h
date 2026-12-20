// SPDX-License-Identifier: BSD-3-Clause
// Feature-only tree policy. Explicit overrides and non-signal nets are preserved.
#pragma once
#include <cstdlib>
#include <stdexcept>
#include <string>
namespace small257 {
enum class Profile { off, lookup8, cap64 };
inline Profile parse(const char* value) {
 const std::string s=value?value:"";
 if(s.empty()||s=="off")return Profile::off;
 if(s=="lookup8")return Profile::lookup8;
 if(s=="cap64")return Profile::cap64;
 throw std::invalid_argument("Unknown ENGINE_SMALL_TREE257 profile");
}
inline Profile mode() {static const auto p=parse(std::getenv("ENGINE_SMALL_TREE257"));return p;}
inline const char* name(Profile p) {switch(p){case Profile::off:return "off";case Profile::lookup8:return "lookup8";case Profile::cap64:return "cap64";}throw std::invalid_argument("Invalid tree profile");}
inline int limit(Profile p) {return p==Profile::off?0:(p==Profile::lookup8?8:64);}
inline float alpha(Profile p,int fanout,bool signal,bool explicit_override,float original) {
 if(fanout<0)throw std::invalid_argument("Negative fanout");
 if(explicit_override||!signal||p==Profile::off||fanout<1||fanout>limit(p))return original;
 return 0.0f;
}
}
