import qrcode
import urllib.parse

# Replace with your email
email = "tapaldivcompune@gmail.com"
subject = "विभागीय आयुक्त कार्यालय पुणे - टपाल."

# URL-encode subject
encoded_subject = urllib.parse.quote(subject)

# mailto URI with subject
mailto_uri = f"mailto:{email}?subject={encoded_subject}"

# Generate QR code
qr = qrcode.QRCode(
    version=1,
    error_correction=qrcode.constants.ERROR_CORRECT_H,
    box_size=10,
    border=4,
)
qr.add_data(mailto_uri)
qr.make(fit=True)

# Save as PNG
img = qr.make_image(fill_color="black", back_color="white")
img.save("email_qr.png")

print("QR code generated and saved as email_qr.png")
