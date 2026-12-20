// Included inside namespace grt in maze.cpp; no original topology is changed.
void FastRouteCore::mazeRouteBatch(const int iter,
                                 const int expand,
                                 const int ripup_threshold,
                                 const int maze_edge_threshold,
                                 const bool ordering,
                                 const int via,
                                 const int L,
                                 const CostParams& cost_params,
                                 float& slack_th)
{
  const auto began=std::chrono::steady_clock::now();
  std::cout<<"ENGINE_V11_WEIGHT="<<batch6::search_weight()<<std::endl;
  const auto pattern12_mode=batch6::pattern_mode();
  const auto pattern12_budget=batch6::maze_budget();
  std::cout<<"ENGINE_V12_POLICY mode="<<pattern12_mode<<" budget="<<pattern12_budget<<std::endl;
  const auto select36_mode=batch6::select_mode36();
  std::cout<<"ENGINE_V43_DETOUR mode="<<batch6::detour_mode43()<<std::endl;
  const int worker_count=batch6::workers();
  batch6::Executor executor(worker_count);
  if (ordering) {
    if (critical_nets_percentage_) slack_th=CalculatePartialSlack();
    StNetOrder();
  }
  h_cost_table_.clear();v_cost_table_.clear();
  for(int i=0;i<40*h_capacity_;++i)h_cost_table_.push_back(getCost(i,true,cost_params));
  for(int i=0;i<40*v_capacity_;++i)v_cost_table_.push_back(getCost(i,false,cost_params));
  struct Task {int net,edge;batch6::Query query;};
  uint64_t selected=0,routed=0,restored=0,expanded=0,pushes=0,peak_queue=0,batches=0;
  uint64_t hash=1469598103934665603ULL;
  double search_seconds=0;
  uint64_t s36_base=0,s36_extra=0,s36_eligible=0,s36_queried=0,s36_skipped=0;
  uint64_t s36_pressure_steps=0,s36_pressure_sum=0;
  uint64_t p_candidates=0,p_steps=0,p_maze=0,p_limits=0,p_kept=0,p_commits=0,p_maze_commits=0;
  const auto hash_int=[&](int n){hash^=uint32_t(n);hash*=1099511628211ULL;};
  const auto update=[&](int net_id,const std::vector<GPoint3D>& path,int sign){
    FrNet* net=nets_[net_id];const int demand=sign*net->getEdgeCost();
    for(size_t i=1;i<path.size();++i) {
      const auto a=path[i-1],b=path[i];
      if(a.x==b.x)graph2d_.updateUsageV(a.x,std::min(a.y,b.y),net,demand);
      else graph2d_.updateUsageH(std::min(a.x,b.x),a.y,net,demand);
    }
  };
  const auto& frozen_graph=graph2d_;
  // 32 consecutive original-order nets per batch, independent of thread count.
  const size_t batch_nets=batch6::batch_width37();
  uint64_t visited_nets37=0,selected_nets37=0,max_tasks37=0;
  for(size_t first=0;first<net_ids_.size();first+=batch_nets) {
    std::vector<Task> tasks;
    for(size_t ni=first;ni<std::min(first+batch_nets,net_ids_.size());++ni) {
      const int net_id=ordering?tree_order_cong_[ni].treeIndex:net_ids_[ni];
      ++visited_nets37;const size_t before_tasks37=tasks.size();
      auto& tree=sttrees_[net_id];
      std::vector<OrderNetEdge> order;netedgeOrderDec(net_id,order);
      for(const auto& entry:order) {
        const int edge_id=entry.edgeID;auto& edge=tree.edges[edge_id];
        const auto& a=tree.nodes[edge.n1];const auto& b=tree.nodes[edge.n2];
        edge.len=std::abs(a.x-b.x)+std::abs(a.y-b.y);
        if(edge.len<=maze_edge_threshold)continue;
        if(edge.route.type!=RouteType::MazeRoute || edge.route.grids.empty())
          throw std::runtime_error("batch6: initial edge has no maze path");
        const auto start=edge.route.grids.front(),finish=edge.route.grids.back();
        if(start.x!=a.x || start.y!=a.y || finish.x!=b.x || finish.y!=b.y)
          throw std::runtime_error("batch6: initial tree/path endpoints differ");
        // newRipupCheck performs serial NDR-aware usage removal, exactly once.
        if(!newRipupCheck(&edge,a.x,a.y,b.x,b.y,ripup_threshold,slack_th,net_id,edge_id))continue;
        int enlarge=std::min(expand,(iter/6+3)*edge.route.routelen);
        if(nets_[net_id]->isCritical())enlarge-=std::min((iter/7)*5,enlarge/2);
        batch6::Query q{{a.x,a.y},{b.x,b.y},
          std::max(0,std::min(a.x,b.x)-enlarge),std::max(0,std::min(a.y,b.y)-enlarge),
          std::min(x_grid_-1,std::max(a.x,b.x)+enlarge),
          std::min(y_grid_-1,std::max(a.y,b.y)+enlarge),double(via)};
        tasks.push_back({net_id,edge_id,q});
      }
      selected_nets37+=tasks.size()>before_tasks37;
    }
    if(tasks.empty())continue;
    max_tasks37=std::max<uint64_t>(max_tasks37,tasks.size());
    ++batches;selected+=tasks.size();
    std::vector<batch6::Result> results(tasks.size());
    const auto search_start=std::chrono::steady_clock::now();
    try {
      executor.run(tasks.size(),[&](size_t i,batch6::Workspace& workspace){
        const auto edge_cost=[&](batch6::Point a,batch6::Point b){
          const bool horizontal=a.y==b.y;const int x=std::min(a.x,b.x),y=std::min(a.y,b.y);
          const int index=horizontal ? frozen_graph.getUsageRedH(x,y)+L*frozen_graph.getLastUsageH(x,y)
                                     : frozen_graph.getUsageRedV(x,y)+L*frozen_graph.getLastUsageV(x,y);
          if(index<0)throw std::runtime_error("batch6: negative usage/history");
          return getCost(index,horizontal,cost_params);
        };
        std::vector<batch6::Point> incumbent;
        if(pattern12_mode!="exact") {
          const auto& old=sttrees_[tasks[i].net].edges[tasks[i].edge].route.grids;
          incumbent.reserve(old.size());for(auto p:old)incumbent.push_back({p.x,p.y});
        }
        const int64_t net_demand=int64_t(nets_[tasks[i].net]->getEdgeCost());
        const auto pressure=[&](batch6::Point a,batch6::Point b)->int64_t {
          const bool horizontal=a.y==b.y;
          const int x=std::min(a.x,b.x),y=std::min(a.y,b.y);
          const int64_t usage=horizontal ? int64_t(frozen_graph.getUsageRedH(x,y))
                                         : int64_t(frozen_graph.getUsageRedV(x,y));
          const int64_t capacity=horizontal ? int64_t(h_capacity_) : int64_t(v_capacity_);
          return std::max<int64_t>(0,usage+net_demand-capacity);
        };
        results[i]=batch6::planned_search43(tasks[i].query,workspace,edge_cost,incumbent,pressure);
      });
      // Validate ALL results before the first graph/tree commit.
      for(size_t i=0;i<tasks.size();++i)
        if(results[i].status==batch6::Status::routed)batch6::validate(tasks[i].query,results[i].path);
    } catch(...) {
      for(const auto& task:tasks)update(task.net,sttrees_[task.net].edges[task.edge].route.grids,1);
      throw;
    }
    search_seconds+=std::chrono::duration<double>(std::chrono::steady_clock::now()-search_start).count();
    for(size_t i=0;i<tasks.size();++i) {
      const auto& task=tasks[i];auto& edge=sttrees_[task.net].edges[task.edge];const auto& result=results[i];
      if(result.status==batch6::Status::routed) {
        std::vector<GPoint3D> path;path.reserve(result.path.size());
        for(auto p:result.path)path.push_back({int16_t(p.x),int16_t(p.y),-1});
        edge.route.grids=std::move(path);edge.route.routelen=int(edge.route.grids.size())-1;
        ++routed;
      } else ++restored; // Work/region/unreachable guard retains the complete old path.
      update(task.net,edge.route.grids,1);
      hash_int(task.net);hash_int(task.edge);
      for(auto p:edge.route.grids){hash_int(p.x);hash_int(p.y);}
      s36_base+=result.select36_base_pattern_candidates;s36_extra+=result.select36_extra_patterns;
      s36_eligible+=result.select36_eligible;s36_queried+=result.select36_queried;
      s36_skipped+=result.select36_gate_skipped;s36_pressure_steps+=result.select36_pressure_steps;
      s36_pressure_sum+=result.select36_pressure_sum;
      p_candidates+=result.pattern_candidates;p_steps+=result.scored_steps;p_maze+=result.maze_attempts;
      p_limits+=result.maze_limit_hits;p_kept+=result.status==batch6::Status::incumbent;
      p_commits+=result.origin==1;p_maze_commits+=result.origin==2;
      expanded+=result.expanded;pushes+=result.pushes;peak_queue=std::max(peak_queue,result.peak_queue);
    }
  }
  h_cost_table_.clear();v_cost_table_.clear();
  const double seconds=std::chrono::duration<double>(std::chrono::steady_clock::now()-began).count();
  const char* directory=std::getenv("ENGINE_V6_BATCH_DIRECTORY");
  if(!directory || !*directory)throw std::runtime_error("batch6: missing evidence directory");
  const std::string filename=std::string(directory)+"/batch_"+std::to_string(num_layers_)+".tsv";
  const std::string policyfile=std::string(directory)+"/policy_"+std::to_string(num_layers_)+".tsv";
  std::ifstream prior(policyfile);const bool policyheader=!prior.good();prior.close();
  std::ofstream policy(policyfile,std::ios::app);
  if(!policy)throw std::runtime_error("pattern12: cannot write policy evidence");
  if(policyheader)policy<<"mode\tbudget\titeration\tselected\tpattern_candidates\tscored_steps\tmaze_attempts\tmaze_limit_hits\tincumbent_kept\tpattern_commits\tmaze_commits\n";
  policy<<pattern12_mode<<'\t'<<pattern12_budget<<'\t'<<iter<<'\t'<<selected<<'\t'<<p_candidates<<'\t'<<p_steps<<'\t'
        <<p_maze<<'\t'<<p_limits<<'\t'<<p_kept<<'\t'<<p_commits<<'\t'<<p_maze_commits<<'\n';
  if(!policy)throw std::runtime_error("pattern12: policy evidence write failed");
  const std::string selectfile=std::string(directory)+"/select36_"+std::to_string(num_layers_)+".tsv";
  std::ifstream selectprior(selectfile);const bool selectheader=!selectprior.good();selectprior.close();
  std::ofstream selectout(selectfile,std::ios::app);
  if(!selectout)throw std::runtime_error("select36: cannot write evidence");
  if(selectheader)selectout<<"mode\titeration\tselected\tqueried\tgate_skipped\tbase_pattern_candidates\textra_patterns\tpressure_steps\teligible\tpressure_sum\n";
  selectout<<select36_mode<<'\t'<<iter<<'\t'<<selected<<'\t'<<s36_queried<<'\t'<<s36_skipped<<'\t'
           <<s36_base<<'\t'<<s36_extra<<'\t'<<s36_pressure_steps<<'\t'<<s36_eligible<<'\t'<<s36_pressure_sum<<'\n';
  if(!selectout)throw std::runtime_error("select36: evidence write failed");
  const std::string feedbackfile=std::string(directory)+"/feedback37_"+std::to_string(num_layers_)+".tsv";
  std::ifstream feedbackprior(feedbackfile);const bool feedbackheader=!feedbackprior.good();feedbackprior.close();
  std::ofstream feedbackout(feedbackfile,std::ios::app);
  if(!feedbackout)throw std::runtime_error("feedback37: cannot write evidence");
  if(feedbackheader)feedbackout<<"iteration\tbatch_nets\tvisited_nets\tselected_nets\tmax_tasks_per_batch\tfeedback_commits\tfeedback_batches\n";
  feedbackout<<iter<<'\t'<<batch_nets<<'\t'<<visited_nets37<<'\t'<<selected_nets37<<'\t'<<max_tasks37<<'\t'<<selected<<'\t'<<batches<<'\n';
  if(!feedbackout)throw std::runtime_error("feedback37: evidence write failed");
  std::ifstream existing(filename);const bool header=!existing.good();existing.close();
  std::ofstream out(filename,std::ios::app);
  if(!out)throw std::runtime_error("batch6: cannot write evidence");
  if(header)out<<"iteration\tworkers\tactive_workers\tbatch_nets\tbatches\tselected\trouted\trestored\texpanded\tpushes\tpeak_queue\tretained_bytes\tpath_hash\tsearch_seconds\ttotal_seconds\n";
  out<<std::setprecision(12)<<iter<<'\t'<<worker_count<<'\t'<<executor.activeWorkers()<<'\t'<<batch_nets<<'\t'<<batches<<'\t'
     <<selected<<'\t'<<routed<<'\t'<<restored<<'\t'<<expanded<<'\t'<<pushes<<'\t'<<peak_queue<<'\t'
     <<executor.retainedBytes()<<'\t'<<hash<<'\t'<<search_seconds<<'\t'<<seconds<<'\n';
  if(!out)throw std::runtime_error("batch6: evidence write failed");
  std::cout<<"ENGINE_V6_BATCH workers="<<worker_count<<" active="<<executor.activeWorkers()
           <<" selected="<<selected<<" routed="<<routed<<" restored="<<restored<<" seconds="<<seconds<<std::endl;
}
