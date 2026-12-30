# from flask import Flask, request, jsonify 
from flask import Flask
from flask_restful import Api
from flask_migrate import Migrate
from flask_cors import CORS
from flask_bcrypt import Bcrypt
from dotenv import load_dotenv
from flask_jwt_extended import JWTManager
from models import db, Users
import os
from datetime import timedelta
from resources.pdf_routes import QuotationPDF, InvoicePDF, ReceiptPDF
from resources.email_routes import SendQuotationEmail, SendInvoiceEmail, SendReceiptEmail
from resources.authentication import (
    Register, Login, RefreshToken, Logout,
    UserList, UserResource, ForgotPassword, ResetPassword,
)
from resources.crud import (    
    Customer, CustomerResource,
    Product, ProductResource,
    Quotation, QuotationResource,
    SalesOrder, SalesOrderResource,
    Invoice, InvoiceResource,
    Receipt, ReceiptResource,
    Supplier, SupplierResource,
    PurchaseOrder, PurchaseOrderResource,
    StockTransaction, StockTransactionResource,
    Project, ProjectResource, 
    CustomerDetail
)
from resources.reports import (
    SalesReport,
    VATReport,
    OutstandingReport,
    MonthlySalesReport,
    DashboardStats
)

from resources.KRA_reports import KRAVATReport, KRAVATReportCSV, KRAVATReportExcel

from resources.vat_settings import (
    VATSettingsList,
    VATSettingsDetail,
    VATSettingsReset,
    VATSettingsCurrent
)

from resources.company_settings import CompanySettingsResource, CompanySettingsReset

from resources.whatsapp import SendQuotationWhatsApp, SendInvoiceWhatsApp, SendReceiptWhatsApp

from resources.client_lpos import (
    ClientLPOList, 
    ClientLPOResource,
    ClientLPOApprove,
    ClientLPOUpload,
    ClientLPOGeneratePDF,
    ClientLPOConvertToInvoice
)

from resources.requisitions import (
    RequisitionList,
    RequisitionResource,
    RequisitionApprove,
    RequisitionConvertToPO,
    RequisitionPDF
)

from resources.supplier_invoices import (
    SupplierInvoiceList,
    SupplierInvoiceResource,
    SupplierInvoicePDF,
    SupplierPaymentList,
    SupplierPaymentResource
)

load_dotenv(override=True)

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", 'sqlite:///data.db')
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY", "default_secret_key")
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(hours=1)
app.config["JWT_REFRESH_TOKEN_EXPIRES"] = timedelta(days=30)
app.config["PASSWORD_RESET_URL"] = os.getenv("PASSWORD_RESET_URL")

db.init_app(app)
migrate = Migrate(app, db)
cors = CORS(app)
bcrypt = Bcrypt(app)
jwt = JWTManager(app)


@jwt.token_verification_loader
def verify_active_account(jwt_header, jwt_payload):
    try:
        user_id = int(jwt_payload.get("sub"))
    except (TypeError, ValueError):
        return False
    user = db.session.get(Users, user_id)
    return bool(user and user.is_active and user.deleted_at is None)


@jwt.token_verification_failed_loader
def inactive_account_token(jwt_header, jwt_payload):
    return {"error": "Account is inactive or unavailable. Please sign in again."}, 401


api = Api(app)

@app.route("/")
def index():
    return "Hello! I am doing a project for Vincent!"

# customer endpoints
api.add_resource(Customer, "/customers")
api.add_resource(CustomerResource, "/customers/<int:customer_id>")
api.add_resource(CustomerDetail, "/customers/<int:customer_id>/details")


# Product endpoints
api.add_resource(Product, "/products")
api.add_resource(ProductResource, "/products/<int:product_id>")


# Quotation endpoints
api.add_resource(Quotation, "/quotations")
api.add_resource(QuotationResource, "/quotations/<int:quotation_id>")


# Sales Order endpoints
api.add_resource(SalesOrder, "/salesorders")
api.add_resource(SalesOrderResource, "/salesorders/<int:order_id>")


# Invoice endpoints
api.add_resource(Invoice, "/invoices")
api.add_resource(InvoiceResource, "/invoices/<int:invoice_id>")


# Receipt endpoints
api.add_resource(Receipt, "/receipts")
api.add_resource(ReceiptResource, "/receipts/<int:receipt_id>")


# Supplier endpoints
api.add_resource(Supplier, "/suppliers")
api.add_resource(SupplierResource, "/suppliers/<int:supplier_id>")


# Purchase Order endpoints
api.add_resource(PurchaseOrder, "/purchaseorders")
api.add_resource(PurchaseOrderResource, "/purchaseorders/<int:po_id>")


# Stock Transaction endpoints
api.add_resource(StockTransaction, "/stocktransactions")
api.add_resource(StockTransactionResource, "/stocktransactions/<int:transaction_id>")


# Project endpoints
api.add_resource(Project, "/projects")
api.add_resource(ProjectResource, "/projects/<int:project_id>")


api.add_resource(Register, "/register")
api.add_resource(Login, "/login")
api.add_resource(RefreshToken, "/refresh")
api.add_resource(Logout, "/logout")
api.add_resource(UserList, "/users")
api.add_resource(UserResource, "/users/<int:user_id>")
api.add_resource(ForgotPassword, "/forgot-password")
api.add_resource(ResetPassword, "/reset-password")


api.add_resource(SalesReport, "/reports/sales")
api.add_resource(VATReport, "/reports/vat")
api.add_resource(OutstandingReport, "/reports/outstanding")
api.add_resource(MonthlySalesReport, "/reports/monthly-sales")
api.add_resource(DashboardStats, "/dashboard")


api.add_resource(QuotationPDF, "/quotations/<int:quotation_id>/pdf")
api.add_resource(InvoicePDF, "/invoices/<int:invoice_id>/pdf")
api.add_resource(ReceiptPDF, "/receipts/<int:receipt_id>/pdf")


api.add_resource(SendQuotationEmail, "/quotations/<int:quotation_id>/email")
api.add_resource(SendInvoiceEmail, "/invoices/<int:invoice_id>/email")
api.add_resource(SendReceiptEmail, "/receipts/<int:receipt_id>/email")


api.add_resource(KRAVATReport, "/reports/kra/vat")
api.add_resource(KRAVATReportCSV, "/reports/kra/vat/csv")
api.add_resource(KRAVATReportExcel, "/reports/kra/vat/excel")


api.add_resource(VATSettingsList, "/vat-settings")
api.add_resource(VATSettingsDetail, "/vat-settings/<int:setting_id>")
api.add_resource(VATSettingsReset, "/vat-settings/reset")
api.add_resource(VATSettingsCurrent, "/vat-settings/current")


api.add_resource(CompanySettingsResource, "/company-settings")
api.add_resource(CompanySettingsReset, "/company-settings/reset")


api.add_resource(SendQuotationWhatsApp, "/quotations/<int:quotation_id>/whatsapp")
api.add_resource(SendInvoiceWhatsApp, "/invoices/<int:invoice_id>/whatsapp")
api.add_resource(SendReceiptWhatsApp, "/receipts/<int:receipt_id>/whatsapp")


api.add_resource(ClientLPOList, "/client-lpos")
api.add_resource(ClientLPOResource, "/client-lpos/<int:lpo_id>")
api.add_resource(ClientLPOApprove, "/client-lpos/<int:lpo_id>/approve")
api.add_resource(ClientLPOUpload, "/client-lpos/<int:lpo_id>/upload")
api.add_resource(ClientLPOGeneratePDF, "/client-lpos/<int:lpo_id>/pdf")
api.add_resource(ClientLPOConvertToInvoice, "/client-lpos/<int:lpo_id>/convert-to-invoice")


api.add_resource(RequisitionList, "/requisitions")
api.add_resource(RequisitionResource, "/requisitions/<int:requisition_id>")
api.add_resource(RequisitionApprove, "/requisitions/<int:requisition_id>/approve")
api.add_resource(RequisitionConvertToPO, "/requisitions/<int:requisition_id>/convert-to-po")
api.add_resource(RequisitionPDF, "/requisitions/<int:requisition_id>/pdf")


api.add_resource(SupplierInvoiceList, "/supplier-invoices")
api.add_resource(SupplierInvoiceResource, "/supplier-invoices/<int:invoice_id>")
api.add_resource(SupplierInvoicePDF, "/supplier-invoices/<int:invoice_id>/pdf")

api.add_resource(SupplierPaymentList, "/supplier-payments")
api.add_resource(SupplierPaymentResource, "/supplier-payments/<int:payment_id>")

if __name__ == "__main__":
    app.run(debug = True)
