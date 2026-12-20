// Standalone deterministic grid search and bulk-synchronous executor.
// No OpenDB, OpenSTA, Graph2D mutations, or logger calls on worker threads.
#pragma once
#include <algorithm>
#include <atomic>
#include <cmath>
#include <condition_variable>
#include <cstdint>
#include <cstdlib>
#include <exception>
#include <functional>
#include <limits>
#include <mutex>
#include <stdexcept>
#include <string>
#include <thread>
#include <tuple>
#include <vector>

namespace batch6 {
struct Point { int x, y; };
inline bool operator==(Point a, Point b) { return a.x == b.x && a.y == b.y; }
struct Query {
  Point from, to;
  int xmin, ymin, xmax, ymax;
  double bend;
};
enum class Status { routed, work_limit, no_path, region_limit, incumbent };
struct Result {
  Status status = Status::no_path;
  double old_cost43=0;
  uint64_t select36_base_pattern_candidates=0,select36_extra_patterns=0;
  uint64_t select36_eligible=0,select36_queried=0,select36_gate_skipped=0;
  uint64_t select36_pressure_steps=0,select36_pressure_sum=0;
  uint64_t pattern_candidates=0,scored_steps=0,maze_attempts=0,maze_limit_hits=0;
  int origin=0; // 0 incumbent/failure; 1 pattern; 2 bounded A*; 3 exact A*
  std::vector<Point> path;
  double cost = 0;
  uint64_t expanded = 0, pushes = 0, peak_queue = 0, cells = 0;
};
struct Limits {
  size_t cells = 1048576;
  uint64_t expanded = 500000;
  size_t queue = 1048576;
};
struct Item { double f, g; int state; };
struct Worse {
  bool operator()(const Item& a, const Item& b) const {
    return std::tie(a.f,a.g,a.state) > std::tie(b.f,b.g,b.state);
  }
};
struct Workspace {
  std::vector<double> distance;
  std::vector<int> parent;
  std::vector<Item> heap;
  size_t retainedBytes() const {
    return distance.capacity()*sizeof(double) + parent.capacity()*sizeof(int)
           + heap.capacity()*sizeof(Item);
  }
};
inline void validate(const Query& q, const std::vector<Point>& path) {
  if (path.empty() || !(path.front()==q.from) || !(path.back()==q.to))
    throw std::runtime_error("batch6: path endpoints differ");
  for (size_t i=0;i<path.size();++i) {
    auto p=path[i];
    if (p.x<q.xmin || p.x>q.xmax || p.y<q.ymin || p.y>q.ymax)
      throw std::runtime_error("batch6: path outside query region");
    if (i && std::abs(p.x-path[i-1].x)+std::abs(p.y-path[i-1].y)!=1)
      throw std::runtime_error("batch6: non-unit path segment");
  }
}

// Read once per query; never change cost accumulation or queue tie-breaking.
inline double search_weight() {
  const char* value=std::getenv("ENGINE_V11_WEIGHT");
  const std::string weight=value?value:"1";
  if(weight=="1")return 1;
  if(weight=="2")return 2;
  if(weight=="4")return 4;
  if(weight=="8")return 8;
  throw std::runtime_error("screen11: ENGINE_V11_WEIGHT must be 1/2/4/8");
}

// Two direction labels per vertex preserve the bend penalty in shortest paths.
// The Manhattan heuristic is admissible because every accepted edge costs >=1.
template<class Cost>
Result search(const Query& q, Workspace& w, const Cost& cost,
              Limits limits = {}, bool heuristic = true) {
  if (q.xmin<0 || q.ymin<0 || q.xmax<q.xmin || q.ymax<q.ymin
      || q.from.x<q.xmin || q.from.x>q.xmax || q.from.y<q.ymin
      || q.from.y>q.ymax || q.to.x<q.xmin || q.to.x>q.xmax
      || q.to.y<q.ymin || q.to.y>q.ymax || !std::isfinite(q.bend) || q.bend<0)
    throw std::runtime_error("batch6: malformed query");
  Result r;
  if (limits.queue<2) {r.status=Status::work_limit;return r;}
  const size_t width=size_t(q.xmax-q.xmin)+1, height=size_t(q.ymax-q.ymin)+1;
  if (width>limits.cells || height>limits.cells || width>limits.cells/height) {
    r.status=Status::region_limit;return r;
  }
  const size_t cells=width*height;
  r.cells=cells;
  if (cells>size_t(std::numeric_limits<int>::max()/2))
    throw std::runtime_error("batch6: query state index overflow");
  w.distance.assign(cells*2,std::numeric_limits<double>::infinity());
  w.parent.assign(cells*2,-1);w.heap.clear();
  const auto id=[&](Point p) { return int((p.y-q.ymin)*width+(p.x-q.xmin)); };
  const auto point=[&](int state) {
    const int cell=state/2;return Point{int(cell%width)+q.xmin,int(cell/width)+q.ymin};
  };
  const double weight=search_weight();
  const auto h=[&](Point p) { return heuristic ? weight*(std::abs(p.x-q.to.x)+std::abs(p.y-q.to.y)) : 0.0; };
  const auto push=[&](Item item) {
    w.heap.push_back(item);std::push_heap(w.heap.begin(),w.heap.end(),Worse{});
    ++r.pushes;r.peak_queue=std::max(r.peak_queue,uint64_t(w.heap.size()));
  };
  for (int dir=0;dir<2;++dir) {
    const int s=id(q.from)*2+dir;w.distance[s]=0;push({double(h(q.from)),0,s});
  }
  const int dx[4]={-1,1,0,0},dy[4]={0,0,-1,1};
  while (!w.heap.empty()) {
    std::pop_heap(w.heap.begin(),w.heap.end(),Worse{});
    const Item cur=w.heap.back();w.heap.pop_back();
    if (cur.g!=w.distance[cur.state]) continue;
    Point p=point(cur.state);
    if (p==q.to) {
      int s=cur.state;
      while (s!=-1) {
        r.path.push_back(point(s));s=w.parent[s];
        if (r.path.size()>cells*2) throw std::runtime_error("batch6: cyclic parents");
      }
      std::reverse(r.path.begin(),r.path.end());validate(q,r.path);
      r.status=Status::routed;r.cost=cur.g;return r;
    }
    if (++r.expanded>limits.expanded) {r.status=Status::work_limit;return r;}
    for (int k=0;k<4;++k) {
      Point next{p.x+dx[k],p.y+dy[k]};
      if (next.x<q.xmin || next.x>q.xmax || next.y<q.ymin || next.y>q.ymax) continue;
      const int direction=k<2?0:1;
      const double edge=cost(p,next);
      if (edge==std::numeric_limits<double>::infinity()) continue;
      if (!std::isfinite(edge) || edge<1) throw std::runtime_error("batch6: edge cost must be >=1");
      const double g=cur.g+edge+((p==q.from || cur.state%2==direction)?0:q.bend);
      const int s=id(next)*2+direction;
      if (g<w.distance[s]) {
        w.distance[s]=g;w.parent[s]=cur.state;
        if (w.heap.size()>=limits.queue) {r.status=Status::work_limit;return r;}
        push({g+h(next),g,s});
      }
    }
  }
  return r;
}

// Included inside batch6, after the unchanged weighted-A* search implementation.
inline std::string pattern_mode() {
  const char* v=std::getenv("ENGINE_V12_MODE");const std::string s=v?v:"exact";
  if(s=="exact"||s=="pattern"||s=="hybrid")return s;
  throw std::runtime_error("pattern12: mode must be exact/pattern/hybrid");
}
inline uint64_t maze_budget() {
  const char* v=std::getenv("ENGINE_V12_MAZE_BUDGET");const std::string s=v?v:"512";
  if(s=="512")return 512;
  if(s=="2048")return 2048;
  if(s=="8192")return 8192;
  throw std::runtime_error("pattern12: maze budget must be 512/2048/8192");
}

template<class Cost>
Result planned_search(const Query& q,Workspace& workspace,const Cost& cost,
                      const std::vector<Point>& incumbent) {
  const std::string mode=pattern_mode();const uint64_t budget=maze_budget();
  if(search_weight()!=1)throw std::runtime_error("pattern12: all policies require weight=1");
  if(mode=="exact") {
    auto r=search(q,workspace,cost);r.maze_attempts=1;
    r.maze_limit_hits=r.status==Status::work_limit||r.status==Status::region_limit;
    r.origin=r.status==Status::routed?3:0;return r;
  }
  if(q.xmin<0||q.ymin<0||q.xmax<q.xmin||q.ymax<q.ymin||!std::isfinite(q.bend)||q.bend<0||
     q.from.x<q.xmin||q.from.x>q.xmax||q.from.y<q.ymin||q.from.y>q.ymax||
     q.to.x<q.xmin||q.to.x>q.xmax||q.to.y<q.ymin||q.to.y>q.ymax)
    throw std::runtime_error("pattern12: malformed query");
  if(incumbent.empty()||!(incumbent.front()==q.from)||!(incumbent.back()==q.to))
    throw std::runtime_error("pattern12: incumbent endpoints differ");
  Result best;best.status=Status::incumbent;best.origin=0;
  // Cost includes the same congestion/history and bends as A*. Early pruning
  // uses positive edge costs; it never truncates a committed path.
  const auto path_cost=[&](const std::vector<Point>& path,double cutoff) {
    double value=0;int last=-1;
    for(size_t j=1;j<path.size();++j) {
      Point a=path[j-1],b=path[j];
      if(std::abs(a.x-b.x)+std::abs(a.y-b.y)!=1)
        throw std::runtime_error("pattern12: non-unit incumbent/candidate");
      ++best.scored_steps;const double edge=cost(a,b);
      if(edge==std::numeric_limits<double>::infinity())return edge;
      if(!std::isfinite(edge)||edge<1)throw std::runtime_error("pattern12: invalid edge cost");
      const int dir=a.y==b.y?0:1;
      value+=edge+((last<0||last==dir)?0:q.bend);last=dir;
      if(value>=cutoff)return value;
    }
    return value;
  };
  const double old_cost=path_cost(incumbent,std::numeric_limits<double>::infinity());
  best.cost=old_cost;best.old_cost43=old_cost;
  std::vector<Point>path;
  const auto candidate=[&](Point a,Point b) {
    ++best.pattern_candidates;path.clear();path.push_back(q.from);
    const auto line=[&](Point to) {
      Point p=path.back();
      if(p.x!=to.x&&p.y!=to.y)throw std::runtime_error("pattern12: non-rectilinear pattern");
      const int dx=(to.x>p.x)-(to.x<p.x),dy=(to.y>p.y)-(to.y<p.y);
      while(!(p==to)){p.x+=dx;p.y+=dy;path.push_back(p);}
    };
    line(a);line(b);line(q.to);
    const double value=path_cost(path,best.cost);
    if(value<best.cost){best.cost=value;best.path=path;best.status=Status::routed;best.origin=1;}
  };
  // Two L patterns; middle X/Y Z patterns; four small outside-bbox detours.
  candidate({q.to.x,q.from.y},q.to);
  candidate({q.from.x,q.to.y},q.to);
  const int xm=(q.from.x+q.to.x)/2,ym=(q.from.y+q.to.y)/2;
  candidate({xm,q.from.y},{xm,q.to.y});
  candidate({q.from.x,ym},{q.to.x,ym});
  const int xs[2]={std::max(q.xmin,std::min(q.from.x,q.to.x)-2),
                   std::min(q.xmax,std::max(q.from.x,q.to.x)+2)};
  const int ys[2]={std::max(q.ymin,std::min(q.from.y,q.to.y)-2),
                   std::min(q.ymax,std::max(q.from.y,q.to.y)+2)};
  for(int x:xs)candidate({x,q.from.y},{x,q.to.y});
  for(int y:ys)candidate({q.from.x,y},{q.to.x,y});
  if(mode=="hybrid"&&!(best.cost<old_cost*0.9)) {
    Limits limits;limits.expanded=budget;
    auto maze=search(q,workspace,cost,limits,true);
    best.maze_attempts=1;best.expanded=maze.expanded;best.pushes=maze.pushes;
    best.peak_queue=maze.peak_queue;best.cells=maze.cells;
    best.maze_limit_hits=maze.status==Status::work_limit||maze.status==Status::region_limit;
    if(maze.status==Status::routed) {
      const double value=path_cost(maze.path,best.cost);
      if(value<best.cost){best.cost=value;best.path=std::move(maze.path);best.status=Status::routed;best.origin=2;}
    }
  }
  if(best.status==Status::routed)validate(q,best.path);
  return best;
}

// Included inside batch6 after the unmodified parent planned_search.
inline std::string select_mode36() {
  const char* v=std::getenv("ENGINE_V36_MODE");const std::string s=v?v:"legacy";
  if(s=="legacy"||s=="gate"||s=="sweep")return s;
  throw std::runtime_error("select36: mode must be legacy/gate/sweep");
}

// Pressure returns nonnegative actual overflow after adding this net's demand;
// congestion history belongs to Cost only. Neither callback may mutate the graph.
template<class Cost,class Pressure>
Result planned_search36(const Query& q,Workspace& workspace,const Cost& cost,
                        const std::vector<Point>& incumbent,const Pressure& pressure) {
  const std::string selection=select_mode36();
  if(selection=="legacy"||pattern_mode()!="hybrid") {
    auto r=planned_search(q,workspace,cost,incumbent);
    r.select36_base_pattern_candidates=r.pattern_candidates;
    r.select36_eligible=r.select36_queried=r.maze_attempts;
    return r;
  }
  const uint64_t budget=maze_budget();
  if(budget!=2048)throw std::runtime_error("select36: gate/sweep hybrid require maze budget 2048");
  if(search_weight()!=1)throw std::runtime_error("pattern12: all policies require weight=1");
  if(q.xmin<0||q.ymin<0||q.xmax<q.xmin||q.ymax<q.ymin||!std::isfinite(q.bend)||q.bend<0||
     q.from.x<q.xmin||q.from.x>q.xmax||q.from.y<q.ymin||q.from.y>q.ymax||
     q.to.x<q.xmin||q.to.x>q.xmax||q.to.y<q.ymin||q.to.y>q.ymax)
    throw std::runtime_error("pattern12: malformed query");
  if(incumbent.empty()||!(incumbent.front()==q.from)||!(incumbent.back()==q.to))
    throw std::runtime_error("pattern12: incumbent endpoints differ");
  Result best;best.status=Status::incumbent;best.origin=0;
  // This scorer and the first eight proposals match PatternSearch.inc verbatim.
  const auto path_cost=[&](const std::vector<Point>& path,double cutoff) {
    double value=0;int last=-1;
    for(size_t j=1;j<path.size();++j) {
      Point a=path[j-1],b=path[j];
      if(std::abs(a.x-b.x)+std::abs(a.y-b.y)!=1)
        throw std::runtime_error("pattern12: non-unit incumbent/candidate");
      ++best.scored_steps;const double edge=cost(a,b);
      if(edge==std::numeric_limits<double>::infinity())return edge;
      if(!std::isfinite(edge)||edge<1)throw std::runtime_error("pattern12: invalid edge cost");
      const int dir=a.y==b.y?0:1;
      value+=edge+((last<0||last==dir)?0:q.bend);last=dir;
      if(value>=cutoff)return value;
    }
    return value;
  };
  const double old_cost=path_cost(incumbent,std::numeric_limits<double>::infinity());
  best.cost=old_cost;best.old_cost43=old_cost;
  std::vector<Point>path;
  const auto candidate=[&](Point a,Point b) {
    ++best.pattern_candidates;path.clear();path.push_back(q.from);
    const auto line=[&](Point to) {
      Point p=path.back();
      if(p.x!=to.x&&p.y!=to.y)throw std::runtime_error("pattern12: non-rectilinear pattern");
      const int dx=(to.x>p.x)-(to.x<p.x),dy=(to.y>p.y)-(to.y<p.y);
      while(!(p==to)){p.x+=dx;p.y+=dy;path.push_back(p);}
    };
    line(a);line(b);line(q.to);
    const double value=path_cost(path,best.cost);
    if(value<best.cost){best.cost=value;best.path=path;best.status=Status::routed;best.origin=1;}
  };
  // Two L patterns; middle X/Y Z patterns; four small outside-bbox detours.
  candidate({q.to.x,q.from.y},q.to);
  candidate({q.from.x,q.to.y},q.to);
  const int xm=(q.from.x+q.to.x)/2,ym=(q.from.y+q.to.y)/2;
  candidate({xm,q.from.y},{xm,q.to.y});
  candidate({q.from.x,ym},{q.to.x,ym});
  const int xs[2]={std::max(q.xmin,std::min(q.from.x,q.to.x)-2),
                   std::min(q.xmax,std::max(q.from.x,q.to.x)+2)};
  const int ys[2]={std::max(q.ymin,std::min(q.from.y,q.to.y)-2),
                   std::min(q.ymax,std::max(q.from.y,q.to.y)+2)};
  for(int x:xs)candidate({x,q.from.y},{x,q.to.y});
  for(int y:ys)candidate({q.from.x,y},{q.to.x,y});
  best.select36_base_pattern_candidates=best.pattern_candidates;
  if(selection=="sweep") {
    // Eight uniformly spaced interior coordinates per endpoint span, rounded
    // down in 64 bits. Skip repeated/base coordinates on small or zero spans.
    const int xlo=std::min(q.from.x,q.to.x),xhi=std::max(q.from.x,q.to.x);
    const int ylo=std::min(q.from.y,q.to.y),yhi=std::max(q.from.y,q.to.y);
    int previous_x=xlo,previous_y=ylo;
    for(int i=1;i<=8;++i) {
      const int x=xlo+int((int64_t(xhi)-xlo)*i/9);
      if(x!=previous_x&&x!=xlo&&x!=xhi&&x!=xm&&x!=xs[0]&&x!=xs[1]) {
        candidate({x,q.from.y},{x,q.to.y});++best.select36_extra_patterns;
      }
      previous_x=x;
    }
    for(int i=1;i<=8;++i) {
      const int y=ylo+int((int64_t(yhi)-ylo)*i/9);
      if(y!=previous_y&&y!=ylo&&y!=yhi&&y!=ym&&y!=ys[0]&&y!=ys[1]) {
        candidate({q.from.x,y},{q.to.x,y});++best.select36_extra_patterns;
      }
      previous_y=y;
    }
  }
  if(!(best.cost<old_cost*0.9)) {
    best.select36_eligible=1;
    const auto& chosen=best.status==Status::routed?best.path:incumbent;
    for(size_t j=1;j<chosen.size();++j) {
      ++best.select36_pressure_steps;
      const int64_t p=pressure(chosen[j-1],chosen[j]);
      if(p<0)throw std::runtime_error("select36: negative pressure");
      if(uint64_t(p)>std::numeric_limits<uint64_t>::max()-best.select36_pressure_sum)
        throw std::runtime_error("select36: pressure sum overflow");
      best.select36_pressure_sum+=uint64_t(p);
    }
    if(best.select36_pressure_sum) {
      best.select36_queried=1;
      Limits limits;limits.expanded=budget;
      auto maze=search(q,workspace,cost,limits,true);
      best.maze_attempts=1;best.expanded=maze.expanded;best.pushes=maze.pushes;
      best.peak_queue=maze.peak_queue;best.cells=maze.cells;
      best.maze_limit_hits=maze.status==Status::work_limit||maze.status==Status::region_limit;
      if(maze.status==Status::routed) {
        const double value=path_cost(maze.path,best.cost);
        if(value<best.cost){best.cost=value;best.path=std::move(maze.path);best.status=Status::routed;best.origin=2;}
      }
    } else best.select36_gate_skipped=1;
  }
  if(best.status==Status::routed)validate(q,best.path);
  else best.path=incumbent; // A failed/limited/no-improvement query keeps ALL points.
  return best;
}

// Included after original planned_search36; no unbounded search or topology edit.
inline std::string detour_mode43() {
  const char* p=std::getenv("ENGINE_V43_DETOUR");const std::string s=p?p:"off";
  if(s=="off"||s=="near"||s=="far")return s;
  throw std::runtime_error("detour43: unknown policy");
}
template<class Cost,class Pressure>
Result planned_search43(const Query& q,Workspace& work,const Cost& cost,
                        const std::vector<Point>& incumbent,const Pressure& pressure) {
  const auto mode=detour_mode43();
  if(pattern_mode()!="pattern"||select_mode36()!="legacy")throw std::runtime_error("detour43: incompatible base mode");
  auto best=planned_search36(q,work,cost,incumbent,pressure);
  if(mode=="off")return best;
  if(best.cost<best.old_cost43*0.9)return best;
  const int distances[2]={mode=="near"?4:8,mode=="near"?8:16};
  const int xlo=std::min(q.from.x,q.to.x),xhi=std::max(q.from.x,q.to.x);
  const int ylo=std::min(q.from.y,q.to.y),yhi=std::max(q.from.y,q.to.y);
  std::vector<Point> path;
  const auto candidate=[&](Point a,Point b) {
    ++best.pattern_candidates;++best.select36_extra_patterns;
    path.clear();path.push_back(q.from);
    const auto line=[&](Point to){
      Point p=path.back();
      if(p.x!=to.x&&p.y!=to.y)throw std::runtime_error("detour43: diagonal waypoint");
      const int dx=(to.x>p.x)-(to.x<p.x),dy=(to.y>p.y)-(to.y<p.y);
      while(!(p==to)){p.x+=dx;p.y+=dy;path.push_back(p);}
    };
    line(a);line(b);line(q.to);
    double value=0;int last=-1;
    for(size_t j=1;j<path.size();++j){
      ++best.scored_steps;const double edge=cost(path[j-1],path[j]);
      if(edge==std::numeric_limits<double>::infinity()){value=edge;break;}
      if(!std::isfinite(edge)||edge<1)throw std::runtime_error("detour43: invalid edge cost");
      const int dir=path[j-1].y==path[j].y?0:1;
      value+=edge+((last<0||last==dir)?0:q.bend);last=dir;
      if(value>=best.cost)break;
    }
    if(value<best.cost){validate(q,path);best.cost=value;best.path=path;best.origin=1;best.status=Status::routed;}
  };
  // Skip any coordinate already tested by the original +/-2 pattern or a prior distance.
  std::vector<int> xs{std::max(q.xmin,xlo-2),std::min(q.xmax,xhi+2)};
  std::vector<int> ys{std::max(q.ymin,ylo-2),std::min(q.ymax,yhi+2)};
  for(int d:distances){
    for(int x:{std::max(q.xmin,xlo-d),std::min(q.xmax,xhi+d)})
      if(std::find(xs.begin(),xs.end(),x)==xs.end()){xs.push_back(x);candidate({x,q.from.y},{x,q.to.y});}
    for(int y:{std::max(q.ymin,ylo-d),std::min(q.ymax,yhi+d)})
      if(std::find(ys.begin(),ys.end(),y)==ys.end()){ys.push_back(y);candidate({q.from.x,y},{q.to.x,y});}
  }
  return best;
}

inline size_t batch_width37() {
  const char* v=std::getenv("ENGINE_V37_BATCH_NETS");
  const std::string s=v?v:"32";
  if(s=="1")return 1;
  if(s=="8")return 8;
  if(s=="32")return 32;
  throw std::runtime_error("feedback37: batch must be 1/8/32");
}
// Fixed batches do not depend on worker count. Only the task assignment changes.
// main thread joins the batch before it may update any routing demand.
class Executor {
 public:
  explicit Executor(int workers):workspaces_(workers),counts_(workers,0) {
    if (workers!=1 && workers!=8 && workers!=32) throw std::runtime_error("batch6: bad workers");
    if (workers==1) return;
    try {for (int i=0;i<workers;++i) threads_.emplace_back([this,i]{worker(i);});}
    catch (...) {stop();throw;}
  }
  ~Executor(){stop();}
  Executor(const Executor&)=delete;
  Executor& operator=(const Executor&)=delete;
  void run(size_t count, std::function<void(size_t,Workspace&)> action) {
    if (threads_.empty()) {
      for (size_t i=0;i<count;++i) {action(i,workspaces_[0]);++counts_[0];}
      return;
    }
    std::unique_lock<std::mutex> lock(mutex_);
    action_=std::move(action);count_=count;next_=0;finished_=0;error_=nullptr;
    ++epoch_;start_.notify_all();
    done_.wait(lock,[this]{return finished_==threads_.size();});
    action_={};if(error_)std::rethrow_exception(error_);
  }
  int activeWorkers() const {
    return int(std::count_if(counts_.begin(),counts_.end(),[](uint64_t n){return n>0;}));
  }
  size_t retainedBytes() const {
    size_t bytes=0;for(const auto& w:workspaces_) bytes+=w.retainedBytes();return bytes;
  }
 private:
  void stop() {
    {std::lock_guard<std::mutex> lock(mutex_);stopping_=true;}
    start_.notify_all();for(auto& t:threads_)if(t.joinable())t.join();
    threads_.clear();
  }
  void worker(int i) {
    uint64_t epoch=0;
    while(true) {
      std::unique_lock<std::mutex> lock(mutex_);
      start_.wait(lock,[&]{return stopping_ || epoch_!=epoch;});
      if(stopping_)return;
      epoch=epoch_;lock.unlock();
      try {
        while(true) {
          size_t task=next_.fetch_add(1,std::memory_order_relaxed);
          if(task>=count_)break;
          action_(task,workspaces_[i]);++counts_[i];
        }
      } catch(...) {
        lock.lock();if(!error_)error_=std::current_exception();lock.unlock();
      }
      lock.lock();if(++finished_==threads_.size())done_.notify_one();
    }
  }
  std::vector<Workspace> workspaces_;
  std::vector<uint64_t> counts_;
  std::vector<std::thread> threads_;
  std::mutex mutex_;
  std::condition_variable start_,done_;
  std::function<void(size_t,Workspace&)> action_;
  std::atomic<size_t> next_{0};
  size_t count_=0,finished_=0;
  uint64_t epoch_=0;
  bool stopping_=false;
  std::exception_ptr error_;
};
inline bool enabled() {
  const char* val=std::getenv("ENGINE_V6_SEARCH_MODE");
  const std::string mode=val?val:"original";
  if(mode=="original")return false;
  if(mode=="batch")return true;
  throw std::runtime_error("batch6: unknown ENGINE_V6_SEARCH_MODE");
}
inline int workers() {
  const char* val=std::getenv("ENGINE_V6_WORKERS");
  const std::string n=val?val:"1";
  if(n=="1")return 1;
  if(n=="8")return 8;
  if(n=="32")return 32;
  throw std::runtime_error("batch6: ENGINE_V6_WORKERS must be 1/8/32");
}
} // namespace batch6
