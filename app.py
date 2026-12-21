import threading
from flask import Flask, render_template, request, jsonify
from concrete_data import (get_recommendation, BUILDING_BASE, USE_CASES,
                           MEMBER_NAMES, MATERIAL_INFO, REGIONS)
import estimate_data
import ml_model

app = Flask(__name__)

threading.Thread(target=ml_model.initialize, daemon=True).start()


@app.route("/")
def index():
    return render_template(
        "index.html",
        buildings=BUILDING_BASE,
        use_cases=USE_CASES,
        members=MEMBER_NAMES,
        materials=MATERIAL_INFO,
        regions=REGIONS,
        finishes=estimate_data.FINISH_LEVELS,
        lots=estimate_data.LOT_SIZES,
    )


@app.route("/api/estimate", methods=["POST"])
def budget_estimate():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request."}), 400
    try:
        result = estimate_data.estimate(
            zip_code=data.get("zip"),
            area=data.get("area"),
            floors=data.get("floors"),
            finish=str(data.get("finish", "")),
            lot=str(data.get("lot", "")),
            custom_psf=data.get("custom_psf"),
        )
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify(result)


@app.route("/api/recommend", methods=["POST"])
def recommend():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request."}), 400

    try:
        floors = int(data.get("floors", 5))
    except (TypeError, ValueError):
        return jsonify({"error": "Number of floors must be a whole number."}), 400
    if not 1 <= floors <= 150:
        return jsonify({"error": "Number of floors must be between 1 and 150."}), 400

    # Pull custom prices if provided by the user
    custom_prices = data.get("prices") or None
    if custom_prices is not None:
        try:
            custom_prices = {k: float(custom_prices[k]) for k in REGIONS["fl_central"]["prices"]}
        except (KeyError, TypeError, ValueError):
            return jsonify({"error": "Material prices must all be numbers."}), 400
        if not all(0 <= v < 1_000_000 for v in custom_prices.values()):
            return jsonify({"error": "Material prices must be zero or more."}), 400

    result = get_recommendation(
        building_type=data.get("building_type", "residential"),
        floors=floors,
        use_case=data.get("use_case", "general_indoor"),
        member=data.get("member", "slab"),
        custom_prices=custom_prices,
    )

    ml_strength = ml_model.predict(
        cement=result["cement_kg"],
        slag=result["slag_kg"],
        flyash=result["flyash_kg"],
        water=result["water_kg"],
        superplasticizer=result["sp_kg"],
        coarseagg=result["coarseagg_kg"],
        fineagg=result["fineagg_kg"],
        age=28,
    )

    result["ml_predicted_strength"] = ml_strength
    result["ml_model_ready"]        = ml_model.is_ready()
    result["ml_error"]              = ml_model.get_error()
    result["required_avg_strength"] = required_average_strength(result["fck"])

    # Cost efficiency: MPa per $10 USD
    if ml_strength and result["total_cost"] > 0:
        result["cost_efficiency"] = round(ml_strength / result["total_cost"] * 10, 2)
    else:
        result["cost_efficiency"] = None

    return jsonify(result)


def required_average_strength(fck):
    """ACI 301 required average strength (MPa) when there is no test record."""
    if fck < 20.7:
        return round(fck + 6.9, 1)
    if fck <= 34.5:
        return round(fck + 8.3, 1)
    return round(1.10 * fck + 4.8, 1)


@app.route("/api/region-prices/<region_key>")
def region_prices(region_key):
    region = REGIONS.get(region_key)
    if not region:
        return jsonify({"error": "Unknown region"}), 404
    return jsonify(region["prices"])


@app.route("/api/model-status")
def model_status():
    return jsonify({"ready": ml_model.is_ready(), "error": ml_model.get_error()})


if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
