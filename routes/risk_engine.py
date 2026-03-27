# routes/risk_engine.py

def clamp(val, min_val, max_val):
    return max(min_val, min(val, max_val))

def assess(payload):
    # This is an educational tool and NOT medical diagnosis.
    personal = payload.get("personal", {})
    lifestyle = payload.get("lifestyle", {})
    family_history = payload.get("familyHistory", {})

    # 1. Condition Mapping with Points
    def get_condition_points_list(c):
        c = (c or "").lower()
        results = []

        # Cardiovascular Diseases
        cardiac_pts = 0
        if "cardiomyopathy" in c: cardiac_pts = max(cardiac_pts, 30)
        elif "coronary artery disease" in c or "coronary" in c: cardiac_pts = max(cardiac_pts, 30)
        elif "hypercholesterolemia" in c or "cholesterol" in c: cardiac_pts = max(cardiac_pts, 25)
        elif "hypertension" in c or "bp" in c: cardiac_pts = max(cardiac_pts, 20)
        elif any(x in c for x in ["heart", "cardio", "arrhythmia"]): cardiac_pts = max(cardiac_pts, 15)
        if cardiac_pts > 0: results.append(("Cardiac", cardiac_pts))

        # Oncology (Cancers)
        oncology_pts = 0
        if "breast cancer" in c or "brca" in c: oncology_pts = max(oncology_pts, 35)
        elif "pancreatic cancer" in c: oncology_pts = max(oncology_pts, 35)
        elif "ovarian cancer" in c: oncology_pts = max(oncology_pts, 30)
        elif "colorectal cancer" in c or "lynch" in c: oncology_pts = max(oncology_pts, 30)
        elif "prostate cancer" in c: oncology_pts = max(oncology_pts, 25)
        elif any(x in c for x in ["cancer", "tumor", "melanoma", "carcinoma", "lymphoma", "sarcoma"]): oncology_pts = max(oncology_pts, 15)
        if oncology_pts > 0: results.append(("Oncology", oncology_pts))

        # Neural Disorders
        neuro_pts = 0
        if "huntington" in c: neuro_pts = max(neuro_pts, 40)
        elif "alzheimer" in c: neuro_pts = max(neuro_pts, 25)
        elif "parkinson" in c: neuro_pts = max(neuro_pts, 25)
        elif any(x in c for x in ["epilepsy", "migraine", "sclerosis", "autism", "dementia", "neuro", "neural", "brain", "nervous"]): neuro_pts = max(neuro_pts, 15)
        if neuro_pts > 0: results.append(("Neural", neuro_pts))

        # Blood & Respiratory
        blood_pts = 0
        if "cystic fibrosis" in c: blood_pts = max(blood_pts, 45)
        elif "sickle cell" in c: blood_pts = max(blood_pts, 40)
        elif "thalassemia" in c: blood_pts = max(blood_pts, 40)
        elif "hemophilia" in c: blood_pts = max(blood_pts, 40)
        elif "alpha-1 antitrypsin" in c: blood_pts = max(blood_pts, 35)
        elif "g6pd" in c: blood_pts = max(blood_pts, 25)
        elif any(x in c for x in ["asthma", "blood", "anemia", "respiratory", "lungs", "copd", "bronchitis", "pneumonia"]): blood_pts = max(blood_pts, 20)
        if blood_pts > 0: results.append(("Blood & Respiratory", blood_pts))

        # Metabolic & Endocrine
        metabolic_pts = 0
        if "type 2 diabetes" in c or "diabetes" in c or "sugar" in c: metabolic_pts = max(metabolic_pts, 35)
        elif "thyroid" in c: metabolic_pts = max(metabolic_pts, 25)
        elif "pcos" in c: metabolic_pts = max(metabolic_pts, 25)
        elif any(x in c for x in ["obesity", "fatty liver", "metabolic", "insulin"]): metabolic_pts = max(metabolic_pts, 20)
        if metabolic_pts > 0: results.append(("Metabolic", metabolic_pts))

        return results

    # ✅ SINGLE helper (you had it twice)
    def get_valid_conditions(rel):
        # Supports keys like "father" and "Father"
        conds = family_history.get(rel.lower(), [])
        if not conds:
            conds = family_history.get(rel.capitalize(), [])
        # Filter out literal "None"
        return [c for c in conds if isinstance(c, str) and c.strip() and c.lower() != "none"]

    # Initialize domain risk with 0% baseline (Fixed to avoid showing unselected domains as top risks)
    domain_risk = {"Cardiac": 0, "Neural": 0, "Metabolic": 0, "Oncology": 0, "Blood & Respiratory": 0}
    domain_conditions = {"Cardiac": set(), "Neural": set(), "Metabolic": set(), "Oncology": set(), "Blood & Respiratory": set()}
    # Track if domain has a REAL medical condition (not just lifestyle)
    domain_has_medical = {"Cardiac": False, "Neural": False, "Metabolic": False, "Oncology": False, "Blood & Respiratory": False}

    # Collect unique conditions from myself + family to contribute to domain risk
    all_unique_conditions = set()
    for rel in ["myself", "father", "mother", "siblings", "grandparents"]:
        for c in get_valid_conditions(rel):
            all_unique_conditions.add(c)

    for c in all_unique_conditions:
        mappings = get_condition_points_list(c)
        for dom, pts in mappings:
            domain_risk[dom] += pts
            domain_conditions[dom].add(c)
            domain_has_medical[dom] = True

    # Cap maximum domain risk at 90% (Improved CLINICAL logic)
    for dom in domain_risk:
        domain_risk[dom] = clamp(domain_risk[dom], 0, 90)

    # ---------- FAMILY INFLUENCE UI (kept as your original logic) ----------
    family_influence_arr = []
    member_points = []
    total_points_for_ui = 0

    for rel in ["father", "mother", "siblings", "grandparents"]:
        conds = get_valid_conditions(rel)
        if conds:
            fam_inf_pts = 0
            for c in conds:
                mappings = get_condition_points_list(c)
                for dom, pts in mappings:
                    fam_inf_pts += pts

            if fam_inf_pts > 0:
                member_points.append({
                    "relation": rel.capitalize(),
                    "conditions": conds,
                    "points": fam_inf_pts
                })
                total_points_for_ui += fam_inf_pts

    if total_points_for_ui > 0:
        exact_percents = []
        sum_floor = 0
        for m in member_points:
            exact = (m["points"] / total_points_for_ui) * 100.0
            floor_val = int(exact)
            exact_percents.append({
                "relation": m["relation"],
                "conditions": m["conditions"],
                "exact": exact,
                "floor_val": floor_val,
                "remainder": exact - floor_val
            })
            sum_floor += floor_val

        remainder_to_distribute = 100 - sum_floor
        exact_percents.sort(key=lambda x: x["remainder"], reverse=True)

        for item in exact_percents:
            final_percent = item["floor_val"]
            if remainder_to_distribute > 0:
                final_percent += 1
                remainder_to_distribute -= 1

            family_influence_arr.append({
                "relation": item["relation"].capitalize(),
                "conditions": item["conditions"],
                "influencePercent": final_percent
            })

        family_influence_arr.sort(key=lambda x: x["influencePercent"], reverse=True)

    # ---------- Lifestyle adjust (domain modifiers) ----------
    activity = lifestyle.get("activity", "Moderately")
    diet = lifestyle.get("diet", "Balanced")
    smoking = lifestyle.get("smoking", "Never")
    high_salt = lifestyle.get("highSalt", False)

    if smoking in ["Regular", "Occasional"]:
        pts = 15 if smoking == "Regular" else 8
        domain_risk["Cardiac"] += pts
        domain_risk["Oncology"] += 10
        domain_conditions["Cardiac"].add("Smoking History")
        domain_conditions["Oncology"].add("Smoking History")

    if high_salt:
        domain_risk["Cardiac"] += 10
        domain_conditions["Cardiac"].add("High Salt Diet")

    if activity in ["Never", "Sedentary"]:
        domain_risk["Metabolic"] += 15
        domain_risk["Cardiac"] += 10
        domain_conditions["Metabolic"].add("Sedentary Lifestyle")

    if diet == "Poor":
        domain_risk["Metabolic"] += 10
        domain_conditions["Metabolic"].add("Poor Diet")

    for dom in domain_risk:
        domain_risk[dom] = clamp(domain_risk[dom], 0, 90)

    # ---------- Format domains output ----------
    domains_output = []
    configs = {
        "Cardiac": {"id": "cardiovascular", "icon": "heart.fill", "accent": "softRed", "name": "Cardiac"},
        "Neural": {"id": "neurological", "icon": "brain.head.profile", "accent": "softPurple", "name": "Neural"},
        "Metabolic": {"id": "metabolic_endocrine", "icon": "bolt.fill", "accent": "softOrange", "name": "Metabolic"},
        "Oncology": {"id": "oncology", "icon": "cross.case.fill", "accent": "softGreen", "name": "Oncology"},
        "Blood & Respiratory": {"id": "blood_respiratory", "icon": "lungs.fill", "accent": "softBlue", "name": "Blood & Respiratory"}
    }

    domain_tips = {
        "Cardiac": ["Monitor blood pressure regularly.", "Engage in cardiovascular exercises.", "Maintain a heart-healthy diet low in sodium."],
        "Neural": ["Engage in cognitive exercises and puzzles.", "Ensure adequate sleep and stress management.", "Maintain a diet rich in omega-3 fatty acids."],
        "Metabolic": ["Monitor blood sugar levels.", "Maintain a balanced diet and healthy weight.", "Stay active to improve insulin sensitivity."],
        "Oncology": ["Stay up to date with recommended screenings.", "Protect your skin from excessive sun exposure.", "Avoid smoking and limit alcohol intake."],
        "Blood & Respiratory": ["Ensure adequate iron and vitamin intake.", "Avoid known respiratory triggers and pollutants.", "Stay hydrated and active."]
    }

    for dom, risk in domain_risk.items():
        # Always include all 5 major domains even if 0% risk to avoid 404s on UI
        # But we will filter them for 'Top Risks' later

        if risk >= 75:
            lvl = "Very High Risk"
        elif risk >= 50:
            lvl = "High Risk"
        elif risk >= 25:
            lvl = "Moderate Risk"
        elif risk > 0:
            lvl = "Low Risk"
        else:
            lvl = "No Risk Detected"

        # Generate Detailed Narrative Summary
        conditions_found = list(domain_conditions[dom])
        lifestyle_factors = [c for c in conditions_found if c in ["Smoking History", "High Salt Diet", "Sedentary Lifestyle", "Poor Diet"]]
        
        verdict_only = f"The assessment indicates a {lvl.lower()} for {dom} health."
        
        # Attribute medical conditions to sources
        personal_conds = []
        family_attributions = [] # List of "Condition from Relation"
        
        # Check myself
        for c in get_valid_conditions("myself"):
            if any(m[0] == dom for m in get_condition_points_list(c)):
                personal_conds.append(c)
        
        # Check family
        for rel in ["father", "mother", "siblings", "grandparents"]:
            rel_conds = get_valid_conditions(rel)
            for rc in rel_conds:
                if any(m[0] == dom for m in get_condition_points_list(rc)):
                    family_attributions.append(f"{rc} (from {rel.capitalize()})")
        
        genetic_narrative = ""
        if personal_conds:
            genetic_narrative += f"This is primarily driven by your personal history of {', '.join(personal_conds)}."
            
        if family_attributions:
            if genetic_narrative: genetic_narrative += " "
            genetic_narrative += f"Genetic susceptibility markers were identified through family history: {', '.join(list(set(family_attributions)))}."
        
        lifestyle_narrative = ""
        if lifestyle_factors:
            lifestyle_narrative = f"Current lifestyle indicators, specifically {', '.join(lifestyle_factors).lower()}, contribute to the physiological stress patterns observed."

        # Combined for backward compatibility
        full_narrative = verdict_only
        if genetic_narrative: full_narrative += " " + genetic_narrative
        if lifestyle_narrative: full_narrative += " " + lifestyle_narrative

        # Short version for overview cards
        short_overview = verdict_only
        if personal_conds:
            short_overview += f" Linked to personal history of {personal_conds[0]}."
        elif family_attributions:
            short_overview += " Influenced by genetic inheritance markers."
        elif lifestyle_factors:
            short_overview += " Impacted by current lifestyle patterns."

        domains_output.append({
            "id": configs[dom]["id"],
            "name": configs[dom]["name"],
            "icon": configs[dom]["icon"],
            "accent": configs[dom]["accent"],
            "riskPercent": risk,
            "riskLevel": lvl,
            "selectedConditions": conditions_found,
            "summary": full_narrative, 
            "verdict": verdict_only,
            "geneticSummary": genetic_narrative,
            "lifestyleSummary": lifestyle_narrative,
            "whyThisRisk": short_overview,
            "tips": domain_tips.get(dom, ["Discuss with your healthcare provider.", "Maintain a healthy lifestyle routine."]),
            "hasMedical": domain_has_medical[dom]
        })

    # Sort: Prioritize medical conditions first, then by risk percentage
    domains_output.sort(key=lambda x: (x["hasMedical"], x["riskPercent"]), reverse=True)
    
    # Filter for Top Risks: Must have medical condition OR > 10% risk from lifestyle
    top_risk_areas = [d for d in domains_output if d["hasMedical"] or d["riskPercent"] > 10]


    # ---------- EXACT WEIGHTED CALCULATION (FIXED FAMILY LOGIC) ----------

    # 1) Personal Risk Score (uses condition weights)
    myself_conditions = get_valid_conditions("myself")
    personal_score_sum = 0
    for c in myself_conditions:
        mappings = get_condition_points_list(c)
        if mappings:
            # Sum up points from all mapped domains for personal score
            personal_score_sum += sum(pts for _, pts in mappings)
    personal_risk = clamp(int(personal_score_sum), 0, 100)

    # ✅ 2) Family History Score (NOW uses condition weights + relation multipliers)
    REL_MULT = {
        "father": 1.0,
        "mother": 1.0,
        "siblings": 0.75,
        "grandparents": 0.5
    }

    family_score_sum = 0.0
    for rel in ["father", "mother", "siblings", "grandparents"]:
        conds = get_valid_conditions(rel)
        for c in conds:
            mappings = get_condition_points_list(c)
            for _, pts in mappings:
                family_score_sum += pts * REL_MULT[rel]

    family_risk = clamp(int(round(family_score_sum)), 0, 100)

    # 3) Lifestyle Risk (your logic kept: unhealthy increases risk)
    activity = lifestyle.get("activity", "Moderately")
    diet = lifestyle.get("diet", "Balanced")
    smoking = lifestyle.get("smoking", "Never")

    activity_deduction = 0
    if activity == "Regularly":
        activity_deduction = 10
    elif activity == "Moderately":
        activity_deduction = 20
    elif activity == "Never":
        activity_deduction = 35

    diet_deduction = 0
    if diet in ["Vegetarian", "Vegan"]:
        diet_deduction = 5
    elif diet == "Poor":
        diet_deduction = 20

    smoking_deduction = 0
    if smoking == "Former":
        smoking_deduction = 10
    elif smoking == "Occasional":
        smoking_deduction = 20
    elif smoking == "Regular":
        smoking_deduction = 35

    lifestyle_health = 100 - activity_deduction - diet_deduction - smoking_deduction
    lifestyle_health = clamp(lifestyle_health, 0, 100)

    lifestyle_risk = clamp(100 - lifestyle_health, 0, 100)

    # Overall Risk Formula
    overall_percent = int((personal_risk * 0.50) + (family_risk * 0.30) + (lifestyle_risk * 0.20))

    # Clinical Impact Adjustments (New rules)
    bonus = 0
    high_risk_domains = [d for d in domains_output if d["riskPercent"] >= 50]
    very_high_risk_domains = [d for d in domains_output if d["riskPercent"] >= 90]

    if very_high_risk_domains:
        bonus += 10
    
    if len(high_risk_domains) >= 3:
        bonus += 15
    elif len(high_risk_domains) == 2:
        bonus += 10

    overall_percent = clamp(overall_percent + bonus, 0, 100)

    # Classification boundaries: 0-30 Low, 31-60 Moderate, 61-100 High
    if overall_percent > 60:
        overall_level = "High Risk"
    elif overall_percent > 30:
        overall_level = "Moderate Risk"
    else:
        overall_level = "Low Risk"

    dominant_category_name = domains_output[0]["name"] if domains_output else "Unknown"

    # ✅ FIXED: Contributor weights now match your formula
    key_contributors = [
        {"factor": "Personal Conditions", "contributionPercent": 50},
        {"factor": "Family History", "contributionPercent": 30},
        {"factor": "Lifestyle Habits", "contributionPercent": 20}
    ]

    # Recommendations mapping (Expanded for better coverage)
    domain_immediate = {
        "Cardiac": ["Schedule a cardiovascular screening (EKG/Lipid panel).", "Consult with a specialist regarding genetic heart markers.", "Implement a low-sodium, heart-healthy dietary plan immediately."],
        "Neural": ["Consult a neurologist for a cognitive baseline assessment.", "Review family history of neurological markers with a specialist.", "Schedule a brain health screening and vascular review."],
        "Metabolic": ["Schedule an HbA1c and fasting glucose test.", "Consult an endocrinologist regarding metabolic markers.", "Begin a daily blood sugar monitoring routine."],
        "Oncology": ["Book age-and-risk-appropriate cancer screenings immediately.", "Consult an oncologist regarding genetic susceptibility markers.", "Perform a comprehensive clinical review of identified risk points."],
        "Blood & Respiratory": ["Schedule a complete blood count (CBC) and specialist review.", "Consult a geneticist regarding hematological markers.", "Monitor oxygen saturation and respiratory capacity regularly."]
    }

    domain_moderate = {
        "Cardiac": ["Monitor heart rate and blood pressure weekly at home.", "Incorporate 30 minutes of moderate aerobic exercise 5 days/week.", "Limit processed foods and saturated fats."],
        "Neural": ["Review family neuro history with a primary care physician.", "Prioritize 7-8 hours of quality sleep for neural recovery.", "Increase intake of Omega-3 fatty acids and antioxidants."],
        "Metabolic": ["Discuss metabolic and dietary interventions with your doctor.", "Increase fiber intake and reduce refined carbohydrates.", "Incorporate strength training to improve insulin sensitivity."],
        "Oncology": ["Monitor for any unusual bodily changes or symptoms.", "Avoid excessive UV exposure and prioritize skin protection.", "Increase consumption of cruciferous vegetables and antioxidants."],
        "Blood & Respiratory": ["Ensure adequate iron and B12 intake.", "Avoid known respiratory pollutants and allergens.", "Practice deep breathing exercises to optimize lung capacity."]
    }

    domain_prevention = {
        "Cardiac": ["Maintain a heart-healthy diet and stay physically active.", "Practice stress-reduction techniques like meditation.", "Keep weight within a healthy clinical range."],
        "Neural": ["Keep your mind active with puzzles and learning.", "Ensure consistent hydration for optimal brain function.", "Stay socially active to support cognitive health."],
        "Metabolic": ["Continue balanced eating habits and portion control.", "Monitor waist circumference as a metabolic health marker.", "Stay hydrated to support metabolic processes."],
        "Oncology": ["Practice standard preventive care and avoid carcinogens.", "Maintain a high-fiber, plant-rich diet.", "Limit alcohol consumption to decrease relative risk."],
        "Blood & Respiratory": ["Stay hydrated and maintain good air quality.", "Practice good posture to support lung expansion.", "Get an annual flu vaccine to protect respiratory health."]
    }

    high_priority = []
    mod_priority = []
    life_advice = []

    # Filter domains: Only include domains with active risk (> 0%) 
    # This prevents unselected/irrelevant domains from appearing in UI lists
    active_domains = [d for d in domains_output if d["riskPercent"] > 0]

    # Use active_domains instead of just top_risk_areas to be more inclusive
    if active_domains:
        for area in active_domains:
            name = area["name"]
            risk_val = area["riskPercent"]
            
            # Add Immediate Actions for High Risk
            if risk_val >= 60 and name in domain_immediate:
                high_priority.extend(domain_immediate[name])
            
            # Add Moderate Actions
            if risk_val >= 30 and name in domain_moderate:
                mod_priority.extend(domain_moderate[name])
            
            # Always add Preventative/Lifestyle Advice for any detected risk
            if name in domain_prevention:
                life_advice.extend(domain_prevention[name])

    # If empty, return empty lists so frontend can decide to hide the section
    if smoking in ["Regular", "Occasional"]:
        life_advice.append("Enroll in a structured smoking cessation program.")
    if activity in ["Never", "Sedentary"]:
        life_advice.append("Increase daily physical activity to at least 30-45 minutes.")
    if lifestyle.get("highSalt", False):
        life_advice.append("Lower your daily sodium intake and avoid processed snacks.")
    if diet == "Poor":
        life_advice.append("Incorporate more whole grains, fruits, and vegetables into your diet.")

    return {
        "overall": {
            "riskLevel": overall_level,
            "riskPercent": overall_percent,
            "healthScore": clamp(100 - overall_percent, 0, 100)
        },
        "domains": active_domains,
        "topRiskAreas": top_risk_areas,
        "keyContributors": key_contributors,
        "familyInfluence": family_influence_arr,
        "recommendations": {
            "highPriority": list(set(high_priority)),
            "moderatePriority": list(set(mod_priority)),
            "lifestyleAdvice": list(set(life_advice))
        },
        "history": [],
        "app_db_overall_percent": overall_percent,
        "app_db_overall_level": overall_level,
        "app_db_dominant_category": dominant_category_name,
        "app_db_risk_breakdown": {d["name"]: d["riskPercent"] for d in domains_output}
    }