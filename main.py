import math

# МОДУЛЬ 1: СМО С ОГРАНИЧЕНИЕМ ПО КАНАЛАМ И ОТКАЗАМИ (M/M/k/0)
def calculate_pure_loss_system(avg_proc_time=1.5, daily_load=36.0, k_channels=4):
    h_lambda = daily_load / 24.0
    h_mu = 1.0 / avg_proc_time
    system_load = h_lambda / h_mu
    
    find_p0 = lambda ch: 1.0 / sum((system_load**i) / math.factorial(i) for i in range(ch + 1))
    find_prejection = lambda ch: (system_load**ch) / math.factorial(ch) * find_p0(ch)
    
    # Поиск k_min через итератор диапазона
    optimal_k = next(c for c in range(1, 100) if (1.0 - find_prejection(c)) >= 0.95)
    
    state_p0 = find_p0(k_channels)
    prob_loss = find_prejection(k_channels)
    efficiency_q = 1.0 - prob_loss
    stream_a = h_lambda * efficiency_q
    busy_clones = system_load * efficiency_q
    load_factor = busy_clones / k_channels
    
    return {
        "k_min": optimal_k, "p0": state_p0, "p_ref": prob_loss,
        "Q": efficiency_q, "A": stream_a, "busy_ch": busy_clones, "factor": load_factor
    }


# МОДУЛЬ 2: МНОГОКАНАЛЬНАЯ СМО С БЕСКОНЕЧНЫМ ОЖИДАНИЕМ (M/M/k/inf)
def calculate_infinite_queue_system(day_volume=288.0, service_duration=10.0, price_weight=0.4, queue_max=2):

    flow_lambda = day_volume / 24.0
    flow_mu = 60.0 / service_duration
    load_ratio = flow_lambda / flow_mu
    
    limit_k = math.floor(load_ratio) + 1
    
    def evaluate_infrastructure(ch):
        sub_sum = sum((load_ratio**i) / math.factorial(i) for i in range(ch))
        tail = (load_ratio**ch) / (math.factorial(ch) * (1.0 - load_ratio / ch))
        p0_val = 1.0 / (sub_sum + tail)
        
        pk_val = (load_ratio**ch) / math.factorial(ch) * p0_val
        q_len = pk_val * (load_ratio / ch) / ((1.0 - load_ratio / ch)**2)
        t_wait = q_len / flow_lambda
        s_len = q_len + load_ratio
        t_sys = t_wait + 1.0 / flow_mu
        
        total_cost = (ch / flow_lambda) + price_weight * t_sys
        return p0_val, q_len, s_len, t_wait, t_sys, total_cost

    p0_m, lq_m, ls_m, wq_m, ws_m, cost_m = evaluate_infrastructure(limit_k)
    
    cheapest_k = min(range(limit_k, limit_k + 20), key=lambda c: evaluate_infrastructure(c)[5])
    
    safe_prob = sum((load_ratio**i) / math.factorial(i) for i in range(limit_k)) * p0_m
    step_p = (load_ratio**limit_k) / math.factorial(limit_k) * p0_m
    for idx in range(1, queue_max + 1):
        safe_prob += step_p * ((load_ratio / limit_k)**idx)
        
    return {
        "ratio": load_ratio, "k_min": limit_k, "k_opt": cheapest_k, "p0": p0_m,
        "Lq": lq_m, "Ls": ls_m, "Wq": wq_m, "Ws": ws_m, "p_limit": safe_prob
    }


# МОДУЛЬ 3: СМО С ОГРАНИЧЕНИЕМ НА МЕСТА В ОЧЕРЕДИ (M/M/k/n)
def calculate_bounded_queue_system(lambda_hour=3.0, item_time=1.0, channels=15, capacity=3, time_limit=8.0, cost_unit=100.0):

    srv_lambda = lambda_hour
    srv_mu = 60.0 / item_time
    total_load = srv_lambda / srv_mu
    
    left_block = sum((total_load**i) / math.factorial(i) for i in range(channels + 1))
    right_block = sum((total_load**i) / (math.factorial(channels) * (channels**(i - channels))) for i in range(channels + 1, channels + capacity + 1))
    zero_state_p = 1.0 / (left_block + right_block)
    
    ref_p = (total_load**(channels + capacity)) / (math.factorial(channels) * (channels**capacity)) * zero_state_p
    capacity_q = 1.0 - ref_p
    capacity_a = srv_lambda * capacity_q
    
    pk_node = (total_load**(channels)) / math.factorial(channels) * zero_state_p
    norm_load = total_load / channels
    
    if norm_load == 1.0:
        mean_q = pk_node * capacity * (capacity + 1) / 2.0
    else:
        struct_mult = norm_load * (1.0 - (capacity + 1) * (norm_load**capacity) + capacity * (norm_load**(capacity + 1)))
        mean_q = pk_node * struct_mult / ((1.0 - norm_load)**2)
        
    active_ch = total_load * capacity_q
    mean_sys = mean_q + active_ch
    wait_h = mean_q / srv_lambda
    sys_h = mean_sys / srv_lambda
    damage = cost_unit * srv_lambda * ref_p * time_limit
    
    return {
        "p0": zero_state_p, "p_ref": ref_p, "Q": capacity_q, "A": capacity_a, "Lq": mean_q,
        "busy": active_ch, "Ls": mean_sys, "Wq_m": wait_h * 60.0, "Ws_m": sys_h * 60.0, "loss": damage
    }


# МОДУЛЬ 4: СМО С НЕУСТОЙЧИВЫМИ ЗАЯВКАМИ (M/M/k + нетерпеливость)
def calculate_impatient_system(in_flow=1.2, duration_val=1.5, ch_val=2, patience_limit=5.0, income_unit=180.0, threshold=0.001):

    out_flow = 1.0 / duration_val
    intensity = in_flow / out_flow
    leave_intensity = 1.0 / patience_limit
    
    main_sum = sum((intensity**i) / math.factorial(i) for i in range(ch_val + 1))
    
    chain_multipliers = []
    series_accumulator = 0.0
    
    for step in range(1, 1000):
        element = math.prod(in_flow / (ch_val * out_flow + step_idx * leave_intensity) for step_idx in range(1, step + 1))
        chain_multipliers.append(element)
        series_accumulator += element
        if element * (intensity**ch_val) / math.factorial(ch_val) < threshold:
            break
            
    p0_final = 1.0 / (main_sum + ((intensity**ch_val) / math.factorial(ch_val)) * series_accumulator)
    pk_anchor = p0_final * (intensity**ch_val) / math.factorial(ch_val)
    
    distribution = [pk_anchor * m for m in chain_multipliers]
    q_count = sum(pos * distribution[pos - 1] for pos in range(1, len(distribution) + 1))
    exit_stream = q_count * leave_intensity
    
    ok_probability = 1.0 - (exit_stream / in_flow)
    active_servers = intensity * ok_probability
    sys_count = q_count + active_servers
    w_queue = q_count / in_flow
    w_system = sys_count / in_flow
    financial_leak = income_unit * exit_stream
    
    return {
        "p0": p0_final, "p_ok": ok_probability, "leakage": exit_stream, "Lq": q_count,
        "Ls": sys_count, "Wq": w_queue, "Ws": w_system, "loss": financial_leak
    }


# МОДУЛЬ 5: ЗАМКНУТАЯ ОДНОКАНАЛЬНАЯ СМО (Модель Энгсета, m=1)
def calculate_engset_system(sources=19, failure_intensity=3.0, repair_duration=1.5, limit_percent=90):
    repair_intensity = 1.0 / repair_duration
    factor_alpha = failure_intensity / repair_intensity
    
    poly_sum = sum(math.factorial(sources) / math.factorial(sources - i) * (factor_alpha**i) for i in range(sources + 1))
    p0 = 1.0 / poly_sum
    
    profile = [(math.factorial(sources) / math.factorial(sources - i)) * (factor_alpha**i) * p0 for i in range(sources + 1)]
    
    target_active = math.ceil((limit_percent / 100.0) * sources)
    max_broken = sources - target_active
    
    condition_prob = sum(profile[i] for i in range(max_broken + 1))
    mean_broken = sum(i * profile[i] for i in range(sources + 1))
    server_load = 1.0 - p0
    mean_queued = mean_broken - server_load
    
    throughput_a = repair_intensity * server_load
    delay_s = mean_broken / (failure_intensity * (sources - mean_broken))
    delay_q = mean_queued / (failure_intensity * (sources - mean_broken))
    
    return {
        "p0": p0, "p_cond": condition_prob, "Ls": mean_broken,
        "A": throughput_a, "Ws_m": delay_s, "Wq_m": delay_q
    }


# МОДУЛЬ 6: ЗАМКНУТАЯ МНОГОКАНАЛЬНАЯ СМО С КОНЕЧНЫМ ЧИСЛОМ ИСТОЧНИКОВ
def calculate_closed_multichannel_system(ch_num=3, source_num=16, lam_source=1.6, repair_h=0.2):
    mu_channel = 1.0 / repair_h
    local_alpha = lam_source / mu_channel
    
    struct_sum = 0.0
    for i in range(ch_num + 1):
        struct_sum += math.comb(source_num, i) * (local_alpha**i)
    for i in range(ch_num + 1, source_num + 1):
        struct_sum += math.comb(source_num, i) * (local_alpha**i) * math.factorial(i) / (math.factorial(ch_num) * (ch_num**(i - ch_num)))
        
    p0 = 1.0 / struct_sum
    
    states = []
    for i in range(source_num + 1):
        if i <= ch_num:
            p_state = math.comb(source_num, i) * (local_alpha**i) * p0
        else:
            p_state = math.comb(source_num, i) * (local_alpha**i) * (math.factorial(i) / (math.factorial(ch_num) * (ch_num**(i - ch_num)))) * p0
        states.append(p_state)
        
    busy_nodes = sum(i * states[i] for i in range(ch_num + 1)) + sum(ch_num * states[i] for i in range(ch_num + 1, source_num + 1))
    free_nodes = ch_num - busy_nodes
    q_len = sum((i - ch_num) * states[i] for i in range(ch_num + 1, source_num + 1))
    sys_len = sum(i * states[i] for i in range(source_num + 1))
    
    abs_a = mu_channel * busy_nodes
    rel_q = abs_a / (lam_source * (source_num - sys_len))
    queue_flag_p = sum(states[i] for i in range(ch_num + 1, source_num + 1))
    
    wait_time = q_len / (lam_source * (source_num - sys_len))
    sys_time = sys_len / (lam_source * (source_num - sys_len))
    
    return {
        "p0": p0, "Lq": q_len, "Ls": sys_len, "ch_free": free_nodes, "ch_busy": busy_nodes,
        "A": abs_a, "Q": rel_q, "p_queue": queue_flag_p, "Wq_min": wait_time * 60.0, "Ws_min": sys_time * 60.0
    }


if __name__ == "__main__":
    print("=" * 70)
    print("МАТЕМАТИЧЕСКИЙ МОДЕЛИРУЮЩИЙ КОМПЛЕКС СМО (НЕЗАВИСИМАЯ СБОРКА)")
    print("=" * 70)
    
    r1 = calculate_pure_loss_system()
    print(f"\n[РЕЗУЛЬТАТЫ МОДУЛЯ 1]\n  Порог каналов (k_min): {r1['k_min']}\n  Вероятность отказа: {r1['p_ref']:.3f}\n  Пропускной коэффициент Q: {r1['Q']:.3f}")
    
    r2 = calculate_infinite_queue_system()
    print(f"\n[РЕЗУЛЬТАТЫ МОДУЛЯ 2]\n  Стационарная граница k: {r2['k_min']}\n  Оптимальный сектор k: {r2['k_opt']}\n  Длина ожидания Lq: {r2['Lq']:.3f}\n  Критерий P(оч <= 2): {r2['p_limit']:.3f}")
    
    r3 = calculate_bounded_queue_system()
    print(f"\n[РЕЗУЛЬТАТЫ МОДУЛЯ 3]\n  Вероятность отказа системы: {r3['p_ref']:.3f}\n  Очередь требований Lq: {r3['Lq']:.3f}\n  Финансовый ущерб: {r3['loss']:.3f} у.е.")
    
    r4 = calculate_impatient_system()
    print(f"\n[РЕЗУЛЬТАТЫ МОДУЛЯ 4]\n  Уровень обслуживания: {r4['p_ok']:.3f}\n  Плотность заявок в СМО Ls: {r4['Ls']:.3f}\n  Упущенный донат/доход в мин: {r4['loss']:.3f}")
    
    r5 = calculate_engset_system()
    print(f"\n[РЕЗУЛЬТАТЫ МОДУЛЯ 5]\n  Вероятность выполнения лимита: {r5['p_cond']:.3f}\n  Интенсивность выхода из ремонта А: {r5['A']:.3f}")
    
    r6 = calculate_closed_multichannel_system()
    print(f"\n[РЕЗУЛЬТАТЫ МОДУЛЯ 6]\n  Вероятность простоя системы P0: {r6['p0']:.3f}\n  Занятые серверные модули: {r6['ch_busy']:.3f}\n  Время в очереди (мин): {r6['Wq_min']:.3f}")
    print("\n" + "=" * 70)