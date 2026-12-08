import io
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.pdfgen import canvas


def generate_lab_receipt_pdf(booking) -> io.BytesIO:
    """Generate a PDF receipt buffer for a LabBooking instance."""
    buffer = io.BytesIO()
    p = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    # Header
    p.setFont("Helvetica-Bold", 18)
    p.drawString(50, height - 55, "MANJU MEDICAL")
    p.setFont("Helvetica", 11)
    p.setFillColor(colors.grey)
    p.drawString(50, height - 74, "Lab Booking Receipt")
    p.setFillColor(colors.black)
    p.line(50, height - 86, width - 50, height - 86)

    # Booking metadata
    y = height - 115
    status_val = getattr(booking.status, "value", str(booking.status))
    form_details = booking.form_details if isinstance(booking.form_details, dict) else {}
    user_obj = getattr(booking, "user", None)
    patient_name = form_details.get("patient_name") or (user_obj.name if user_obj else "N/A")
    patient_phone = form_details.get("phone") or (user_obj.phone if user_obj else "N/A")

    meta_rows = [
        ("Receipt / Booking ID:", str(booking.id)),
        ("Patient Name:", str(patient_name)),
        ("Phone:", str(patient_phone)),
        ("Preferred Date:", str(booking.preferred_date)),
        ("Payment Method:", str(booking.payment_method)),
        ("Status:", str(status_val)),
    ]
    for label, value in meta_rows:
        p.setFont("Helvetica-Bold", 10)
        p.drawString(50, y, label)
        p.setFont("Helvetica", 10)
        p.drawString(185, y, value)
        y -= 18

    # Items header
    y -= 12
    p.line(50, y, width - 50, y)
    y -= 20
    p.setFont("Helvetica-Bold", 10)
    p.drawString(50, y, "Test / Package")
    p.drawString(340, y, "Type")
    p.drawRightString(width - 50, y, "Price (INR)")
    y -= 8
    p.line(50, y, width - 50, y)
    y -= 18

    # Line items
    p.setFont("Helvetica", 10)
    items = booking.booked_items if isinstance(booking.booked_items, list) else []
    for item in items:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title", "Lab Test"))[:48]
        item_type = str(item.get("type", "-"))
        price = float(item.get("price", 0.0))
        p.drawString(50, y, title)
        p.drawString(340, y, item_type)
        p.drawRightString(width - 50, y, f"{price:.2f}")
        y -= 18
        if y < 90:
            p.showPage()
            y = height - 60
            p.setFont("Helvetica", 10)

    # Total
    y -= 6
    p.line(50, y, width - 50, y)
    y -= 22
    p.setFont("Helvetica-Bold", 12)
    p.drawString(50, y, "Total Amount:")
    p.drawRightString(width - 50, y, f"INR {float(booking.total_amount or 0):.2f}")

    # Footer
    p.setFont("Helvetica-Oblique", 9)
    p.setFillColor(colors.grey)
    p.drawString(50, 45, "Thank you for choosing Manju Medical. This is a computer-generated receipt.")

    p.showPage()
    p.save()
    buffer.seek(0)
    return buffer
