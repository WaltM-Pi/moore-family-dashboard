from contextlib import closing

from flask import Blueprint, jsonify, request

from household_chores import (
    initialize_chores,
    get_current_chores,
    get_chore_history,
    update_occurrence
)

from household_chore_seed import seed_household_chores


def create_household_chore_blueprint(connect):

    bp = Blueprint(
        "household_chores",
        __name__,
        url_prefix="/api/chores"
    )

    def prepare(conn):

        conn.execute("BEGIN IMMEDIATE")

        initialize_chores(conn)
        seed_household_chores(conn)

    @bp.get("/today")
    def today():

        with closing(connect()) as conn:

            prepare(conn)

            items = get_current_chores(conn)

            conn.commit()

        return jsonify(items)

    @bp.get("/templates")
    def templates():

        with closing(connect()) as conn:

            prepare(conn)

            items = conn.execute("""
                SELECT *
                FROM household_chore_templates
                ORDER BY
                    CASE frequency
                        WHEN 'daily' THEN 0
                        WHEN 'weekly' THEN 1
                        WHEN 'monthly' THEN 2
                        ELSE 3
                    END,
                    weekday,
                    month_day,
                    id
            """).fetchall()

            result = [dict(item) for item in items]

            conn.commit()

        return jsonify(result)

    @bp.get("/history")
    def history():

        with closing(connect()) as conn:

            prepare(conn)

            items = get_chore_history(conn)

            conn.commit()

        return jsonify(items)

    @bp.patch("/occurrences/<int:occurrence_id>")
    def update(occurrence_id):

        data = request.get_json(silent=True)

        if not isinstance(data, dict):

            return jsonify(
                error="Invalid chore data."
            ), 400

        try:

            with closing(connect()) as conn:

                prepare(conn)

                result = update_occurrence(
                    conn,
                    occurrence_id,
                    data.get("status"),
                    data.get("completed_by")
                )

                conn.commit()

        except LookupError as error:

            return jsonify(error=str(error)), 404

        except ValueError as error:

            return jsonify(error=str(error)), 400

        return jsonify(result)

    @bp.post("/templates")
    def create_routine():

        from household_chore_management import create_template

        try:

            with closing(connect()) as conn:

                prepare(conn)

                result = create_template(
                    conn,
                    request.get_json(silent=True)
                )

                conn.commit()

        except ValueError as error:

            return jsonify(error=str(error)), 400

        return jsonify(result), 201

    @bp.put("/templates/<int:template_id>")
    def edit_routine(template_id):

        from household_chore_management import update_template

        try:

            with closing(connect()) as conn:

                prepare(conn)

                result = update_template(
                    conn,
                    template_id,
                    request.get_json(silent=True)
                )

                conn.commit()

        except LookupError as error:

            return jsonify(error=str(error)), 404

        except ValueError as error:

            return jsonify(error=str(error)), 400

        return jsonify(result)

    @bp.get("/rescheduled")
    def rescheduled():

        from household_chore_rescheduling import (
            get_rescheduled_chores
        )

        with closing(connect()) as conn:

            prepare(conn)

            result = get_rescheduled_chores(conn)

            conn.commit()

        return jsonify(result)

    @bp.patch("/occurrences/<int:occurrence_id>/reschedule")
    def reschedule(occurrence_id):

        from household_chore_rescheduling import (
            reschedule_occurrence
        )

        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify(error="Invalid rescheduling data"), 400

        try:

            with closing(connect()) as conn:

                prepare(conn)

                result = reschedule_occurrence(
                    conn,
                    occurrence_id,
                    data.get("date")
                )

                conn.commit()

        except LookupError as error:

            return jsonify(error=str(error)), 404

        except ValueError as error:

            return jsonify(error=str(error)), 400

        return jsonify(result)

    return bp
