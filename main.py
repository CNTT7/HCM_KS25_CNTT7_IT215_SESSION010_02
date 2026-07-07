# Trong đoạn mã nguồn hiện tại, việc sử dụng phương thức .one() để lấy chi tiết một đơn hàng là nguyên nhân trực tiếp dẫn đến việc hệ thống bị sập logic và lộ Stack Trace. Bản chất của .one() trong SQLAlchemy đòi hỏi câu lệnh truy vấn phải trả về chính xác một bản ghi. Khi Frontend gửi một yêu cầu với order_id = 999 (một ID không hề tồn tại trong database MySQL), hệ thống sẽ vi phạm quy tắc này và lập tức ném ra ngoại lệ sqlalchemy.orm.exc.NoResultFound. Do lập trình viên không sử dụng cơ chế bắt ngoại lệ (try...except), lỗi này sẽ bị đẩy ngược ra tầng chạy của FastAPI. FastAPI khi gặp một ngoại lệ chưa được xử lý sẽ tự động chuyển đổi nó thành mã lỗi hệ thống 500 Internal Server Error, đồng thời xuất toàn bộ Stack Trace từ sâu trong mã nguồn (bao gồm cả đường dẫn thư mục, cấu trúc bảng orders) trả về cho Client. Điều này không chỉ làm giảm trải nghiệm người dùng mà còn tạo ra lỗ hổng bảo mật nghiêm trọng để kẻ tấn công khai thác cấu trúc hệ thống.

# Để giải quyết triệt để lỗi này và đảm bảo an toàn hệ thống, phương thức tối ưu nhất là thay thế .one() bằng .first(). Khi sử dụng .first(), nếu không tìm thấy bản ghi nào khớp với điều kiện, SQLAlchemy sẽ không ném ra lỗi mà chỉ nhẹ nhàng trả về giá trị None. Lúc này, mã nguồn có thể chủ động kiểm tra kết quả trả về bằng câu lệnh điều kiện if not order:. Nếu kết quả là None, API sẽ chủ động kích hoạt HTTPException(status_code=404, detail="Order not found") từ thư viện FastAPI. Cách tiếp cận này giúp kiểm soát hoàn toàn luồng dữ liệu, che giấu các thông tin hệ thống nhạy cảm, đồng thời trả về đúng mã trạng thái 404 Not Found chuẩn RESTful API.

from fastapi import FastAPI, status, Depends, HTTPException
from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.orm import declarative_base, sessionmaker, Session

DATABASE_URL = "mysql+pymysql://root:password@localhost:3306/ecommerce_db"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class OrderModel(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True)
    customer_name = Column(String(100))
    total_price = Column(Integer)

app = FastAPI()

# Dependency giải phóng Connection Pool an toàn
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/orders/{order_id}", status_code=status.HTTP_200_OK)
def get_order_detail(order_id: int, db: Session = Depends(get_db)):
    # Thay thế .one() bằng .first() để tránh ném lỗi Crash hệ thống khi không tìm thấy dữ liệu
    order = db.query(OrderModel).filter(OrderModel.id == order_id).first()
    
    # Bẫy dữ liệu: Chủ động xử lý tình huống ID không tồn tại
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order with id {order_id} not found"
        )
        
    return {
        "id": order.id, 
        "customer": order.customer_name,
        "total_price": order.total_price
    }