#pragma once
#include <cstdlib>
#include <cstddef>
#include <iostream>
#include <stdexcept>
#include <string>

namespace retry39 {
inline std::string mode() {
  const char* v=std::getenv("ENGINE_V39_NDR_BATCH");const std::string s=v?v:"native";
  if(s=="native"||s=="quarter"||s=="half"||s=="all")return s;
  throw std::runtime_error("retry39: mode must be native/quarter/half/all");
}
inline std::size_t count(std::size_t pool,const std::string& policy) {
  const std::size_t denominator=policy=="native"?10:policy=="quarter"?4:policy=="half"?2:policy=="all"?1:0;
  if(!denominator)throw std::runtime_error("retry39: invalid policy");
  return pool/denominator+(pool%denominator!=0);
}
}
