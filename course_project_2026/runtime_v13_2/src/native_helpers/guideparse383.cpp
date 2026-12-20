// Participant-authored ASCII guide scanner; unsupported syntax uses Python.
// No routing, geometric predicate, net membership or connectivity changes.
#include <array>
#include <charconv>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <limits>
#include <string>
#include <string_view>
#include <type_traits>
#include <vector>
#ifdef _WIN32
#define EXPORT383 extern "C" __declspec(dllexport)
#else
#define EXPORT383 extern "C"
#endif
namespace {
bool space(unsigned char c) {
  return c==' ' || (c>=9 && c<=13);
}
bool ends(std::string_view s, std::string_view suffix) {
  return s.size()>=suffix.size() && s.substr(s.size()-suffix.size())==suffix;
}
bool selected(std::string_view s) {
  return ends(s,"_BOT") || ends(s,"_TOP") || ends(s,"_SN0")
      || ends(s,"_SN1") || ends(s,"_SN2");
}
bool metal(std::string_view s) {
  constexpr char prefix[]="metal";
  if(s.size()<=5) return false;
  for(size_t i=0;i<5;++i) {
    const unsigned char c=s[i];
    if(c!=prefix[i] && c!=prefix[i]-'a'+'A') return false;
  }
  for(size_t i=5;i<s.size();++i) if(s[i]<'0' || s[i]>'9') return false;
  return true;
}
bool integer(std::string_view s, int64_t& value) {
  if(s.empty()) return false;
  if(s.front()=='+') {s.remove_prefix(1);if(s.empty() || s.front()=='-')return false;}
  auto result=std::from_chars(s.data(),s.data()+s.size(),value,10);
  return result.ec==std::errc() && result.ptr==s.data()+s.size();
}
template<class T> void append(std::vector<char>& out,T value) {
  for(size_t i=0;i<sizeof(T);++i) out.push_back(static_cast<char>(
      static_cast<typename std::make_unsigned<T>::type>(value)>>(8*i)));
}
void string(std::vector<char>& out,std::string_view s) {
  append<uint32_t>(out,static_cast<uint32_t>(s.size()));
  out.insert(out.end(),s.begin(),s.end());
}
}
EXPORT383 int guide383_parse(const char* path, void** output, size_t* length,
                            size_t* scanned, size_t* retained) noexcept {
  *output=nullptr;*length=0;*scanned=0;*retained=0;
  try {
    std::ifstream f(path,std::ios::binary);
    if(!f) return 1;
    std::vector<char> out;std::string line,current;
    while(std::getline(f,line)) {
      for(size_t i=0;i<line.size();++i) {
        const unsigned char c=line[i];
        if(c>=128 || (c<32&&!space(c)) || (c=='\r'&&i+1!=line.size()))return 1;
      }
      std::string_view s(line);while(!s.empty()&&space(s.front()))s.remove_prefix(1);
      while(!s.empty()&&space(s.back()))s.remove_suffix(1);
      if(s.empty() || s=="(") continue;
      if(s==")") {current.clear();continue;}
      std::array<std::string_view,5> fields;size_t count=0;
      while(!s.empty()) {
        if(count==5)return 1;
        size_t n=0;while(n<s.size()&&!space(s[n]))++n;
        fields[count++]=s.substr(0,n);s.remove_prefix(n);
        while(!s.empty()&&space(s.front()))s.remove_prefix(1);
      }
      if(count==1) {current=std::string(fields[0]);continue;}
      if(count!=5)return 1;
      if(current.empty())continue;
      if(!metal(fields[4]))return 1;
      std::array<int64_t,4> xy;
      for(size_t i=0;i<4;++i)if(!integer(fields[i],xy[i]))return 1;
      ++*scanned;
      if(selected(current)) {
        if(current.size()>std::numeric_limits<uint32_t>::max()
           || fields[4].size()>std::numeric_limits<uint32_t>::max())return 1;
        string(out,current);string(out,fields[4]);
        for(int64_t x:xy)append<int64_t>(out,x);
        ++*retained;
        if(out.size()>256*1024*1024)return 1;
      }
    }
    if(!f.eof())return 1;
    void* data=std::malloc(out.empty()?1:out.size());if(!data)return 1;
    if(!out.empty())std::memcpy(data,out.data(),out.size());
    *output=data;*length=out.size();return 0;
  } catch(...) {return 1;}
}
EXPORT383 void guide383_free(void* data) noexcept {std::free(data);}
