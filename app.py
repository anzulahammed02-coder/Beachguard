import os
from flask import Flask, render_template, redirect, url_for, flash, request, jsonify
from config import Config
from models import db, Report
from forms import ReportForm
from werkzeug.utils import secure_filename

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Initialize database
    db.init_app(app)

    # Create upload folder & database on startup
    with app.app_context():
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        db.create_all()

    # -------------------- ROUTES --------------------

    @app.route('/')
    def index():
        return render_template('index.html')

    @app.route('/map')
    def map_view():
        return render_template('map.html')

    @app.route('/report', methods=['GET', 'POST'])
    def report():
        form = ReportForm()

        if form.validate_on_submit():
            image_path = None
            file = request.files.get('image')

            # Handle file upload
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(save_path)
                image_path = f"static/uploads/{filename}"

            # Save report
            r = Report(
                title=form.title.data or 'Beach waste report',
                description=form.description.data,
                waste_type=form.waste_type.data,
                severity=form.severity.data,
                latitude=form.latitude.data,
                longitude=form.longitude.data,
                image_path=image_path
            )

            db.session.add(r)
            db.session.commit()

            flash('Report submitted! Thank you 🙏', 'success')
            return redirect(url_for('index'))

        return render_template('report.html', form=form)

    @app.route('/api/reports')
    def api_reports():
        reports = Report.query.order_by(Report.created_at.desc()).all()
        data = []

        for r in reports:
            img_url = None
            if r.image_path:
                filename = os.path.basename(r.image_path)
                img_url = url_for('static', filename=f'uploads/{filename}')

            data.append({
                'id': r.id,
                'title': r.title,
                'lat': r.latitude,
                'lng': r.longitude,
                'waste_type': r.waste_type,
                'severity': r.severity,
                'status': r.status,
                'image_url': img_url,
                'created_at': r.created_at.isoformat()
            })

        return jsonify(data)

    @app.route('/pick-location')
    def pick_location():
        return render_template('pick_location.html')

    return app


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True)
